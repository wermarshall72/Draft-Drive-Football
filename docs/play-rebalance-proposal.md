# Offensive Play-Family Rebalance: Proposal

Status: **approved and implemented** (2026-11-28; every recommendation in §9
accepted, save format 7). The prototype numbers below were confirmed by the
built game: `scripts/measure_football_balance.py --skip-plays` (300 games
each) gives combined points 36.09 → 32.40 (−10.2%) and yards per snap 6.25 →
5.72 (−8.5%), with 2.26 gains of 20+ and 0.71 of 40+ per game. The
throwaway prototype script used for §8 has been deleted; its tables are kept
as the record of the proposal.

## 0. Summary

**What changes, in plain words.**

- **Three runs and three passes.** The six play families become Toss Run,
  Option, Inside Run (runs) and Screen Pass, Play-Action Pass, Deep Pass
  (passes). Each keeps its pair of contributing positions from the decided
  table, so drafting and partner bonuses still work the same way.
- **Big plays.** Every clean run or catch has a small chance to **break away**
  for a long gain (15 to 75 yards, often a touchdown). Deep Pass breaks away
  most and longest; Inside Run least. Today no play ever gains more than about
  25 yards; with the proposal about 2.2 plays a game gain 20+ yards and about
  0.7 gain 40+.
- **Runs can lose yards.** Runs have a small tackle-for-loss chance. The Option
  is boom-or-bust: the best run when the defense isn't stopping it, the worst
  play in the game when it is (big losses and fumbles).
- **Offense about 10% harder.** Combined points per game drop 10.9% and yards
  per snap 8.7%, for both teams, at every difficulty (§8). Run cards also get 5
  seconds shorter clocks; without that, points drop 10% but yards per snap
  only about 2% (the trade-off is in §8.3).
- **Balanced runs and passes.** Measured in games, the three runs and the three
  passes average within a few tenths of a yard per call once turnovers are
  counted; Deep Pass stays the highest-yield and least consistent call.
- **No new decisions per play.** Breakaways and losses are rolled inside the
  existing play; the 15-30 minute run goal is unaffected (snaps per game stay
  at today's ~84).

**What stays.** All 24 defense calls keep their card IDs and their two
defensive positions; 5 are renamed to fit. 24 of the 36 plays keep their card
IDs; 12 are retired and 12 are new. The secret-defense rules hold (§6). Old
saves convert in a dict-only migration (save format 7, §7).

**Open decisions** are listed in §9; the build plan is in §10.

## 1. The six families

**In short.** The table below is the whole new model. "Normal gain" is what a
play gains when it neither breaks away nor loses yards; it is centered on the
card's base yards and moved by the power edge, coach and perk bonuses as
today. A **loss** is a tackle for loss (runs only). A **breakaway** replaces the
normal gain with a long roll. "When stopped" means the defense call stops that
family (today's "countered").

### 1.1 Family table

| Family | Type | Offense | Defense that stops it | Card base yards | Card clock (s) | Normal-gain spread (±) | Incompletion | Interception | Fumble | Loss chance (largest loss) | Breakaway chance | Breakaway gain |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Toss Run | Run | QB + RB | LB + CB | 6.2-7.2 | 17-25 | 2.5 | — | — | 1.5% | 8% (5 yds) | 4% | 15-50 |
| Option | Run | QB + O-line | S + D-line | 5.1-7.5 | 17-24 | 3.0 | — | — | 2.0% | 8% (5 yds) | 4% | 15-55 |
| Inside Run | Run | RB + O-line | D-line + LB | 5.8-6.6 | 18-23 | 1.5 | — | — | 1.2% | 6% (4 yds) | 2.5% | 15-45 |
| Screen Pass | Pass | RB + WR | D-line + CB | 5.7-6.8 | 19-27 | 3.0 | 14% | 1.2% | — | — | 3.5% | 15-50 |
| Play-Action Pass | Pass | WR + O-line | S + LB | 6.7-8.9 | 28-32 | 3.0 | 30% | 2.5% | — | — | 5% | 20-55 |
| Deep Pass | Pass | QB + WR | S + CB | 11.2-13.2 | 28-35 | 5.0 | 45% | 4.5% | — | — | 9% | 25-75 |

The spread adds to today's volatility spread (players' volatility × 6), so
volatility upgrades still steady results. Breakaway gains are uniform in the
range and stop at the goal line (a touchdown).

### 1.2 When the defense call stops the family

| Family | Yards off the normal gain | Incompletion | Turnover | Loss chance | Breakaway chance |
|---|---|---|---|---|---|
| Toss Run | −0.5 | — | +0.5 pp | +8 pp (16%) | halved (2%) |
| **Option** | **−2.5** | — | **+3 pp (5% fumble)** | **+20 pp (28%)** | **×0.3 (1.2%)** |
| Inside Run | −0.5 | — | +0.5 pp | +6 pp (12%) | halved (1.25%) |
| Screen Pass | −0.5 | +4 pp | +0.5 pp | — | halved (1.75%) |
| Play-Action Pass | −0.5 | +4 pp | +0.5 pp | — | halved (2.5%) |
| Deep Pass | −0.5 | +4 pp | +0.5 pp | — | halved (4.5%) |

The existing stop multipliers (defense power ×1.12, offense ×0.96) still apply
to every family; together with the −0.5 that is worth about 3 yards on a
normal gain, as today. Only the Option's stop is harsher.

**Plain-language family notes.**

- **Toss Run:** the QB pitches to the back on the edge. Steady, a few losses,
  a decent breakaway chance. The weakest-looking run on paper, so its normal
  gain sits a little higher than Inside Run's.
- **Option:** the QB reads the defense and keeps or pitches. Highest normal
  gain of the runs and a real breakaway threat when open; when the call stops
  it, about 1 snap in 3 loses yards and 1 in 20 is fumbled.
- **Inside Run:** the safe, short-yardage run. Fewest losses and fumbles,
  rarest and shortest breakaways.
- **Screen Pass:** a quick throw behind the line; the lowest incompletion rate
  of the passes, a run-like profile through the air.
- **Play-Action Pass:** fake the handoff, throw intermediate. Mid risk, mid
  reward.
- **Deep Pass:** the highest expected yards, most incompletions and
  interceptions, the most and longest breakaways.

### 1.3 Order on one play (the new steps in bold)

1. Estimate: power, counters, normal-gain center, coach and perk yards, family
   yardage multiplier, −5 to 25 cap, risk odds (unchanged order).
2. Roll the normal gain, then the catch (passes) or fumble (runs), as today.
3. Completion reroll, result swaps (as today).
4. **Big-play roll** on a clean run or catch, one match-RNG draw:
   - below the loss chance (runs): the play loses 1 to the largest loss
     (the result is the smaller of that and the normal gain);
   - else below loss + breakaway chance: **breakaway**; the gain becomes
     the larger of the normal gain and a uniform roll in the family range;
   - else the normal gain stands.
5. Yards perks, then defensive caps, then spot perks, clock, cards (as today).

Two-point tries do not take the big-play roll (no losses, no breakaways); they
keep today's resolution.

### 1.4 Constants and formulas that change in `football_simulator.py`

| Today | Proposal |
|---|---|
| `OFFENSIVE_BASELINE_YARDAGE_BONUS = 3.5`, `RUN_BASELINE_YARDAGE_ADJUSTMENT = -3.75`, `PASS_BASELINE_YARDAGE_ADJUSTMENT = 1.0` | Card `base_yards` become the real normal-gain center (§2). `OFFENSIVE_BASELINE_YARDAGE_BONUS` stays as the one global difficulty dial at **0.0**; both run/pass adjustments are deleted. |
| `PASS_INCOMPLETE_BASE_PROBABILITY = 0.29` (one value), clamp 12-52% | A per-family incompletion base (14% / 30% / 45%), clamp **8-65%**. `MATCHUP_INCOMPLETE_SENSITIVITY` (0.16) unchanged. |
| `PASS_INTERCEPTION_PROBABILITIES` (five pass families), clamp 0.5-10% | Screen 1.2%, Play-Action 2.5%, Deep 4.5%; clamp **0.5-12%**. |
| `RUN_FUMBLE_PROBABILITIES = {RB_RUN: 0.012}`, clamp 0.3-8% | Toss 1.5%, Option 2.0%, Inside 1.2%; clamp **0.3-10%**. |
| `MATCHED_SCHEME_YARDAGE_PENALTY = 0.5`, `MATCHED_SCHEME_TURNOVER_BONUS = 0.005` (all families) | Same values, except Option: −2.5 yards and +3 pp fumble when stopped. |
| `MIN_PLAY_YARDAGE = -5`, `MAX_PLAY_YARDAGE = 25` | Unchanged for the normal gain. Breakaways bypass the 25 cap (they stop at the goal line). |
| — | New per-family `FAMILY_PROFILES` table: spread, loss chance and largest loss, stopped loss bonus, breakaway chance, stopped breakaway multiplier, breakaway range. New `RUN_FAMILIES` / `PASS_FAMILIES` sets replace every `is FootballCardFamily.RB_RUN` run check. |
| `FootballPlayEstimate.expected_yards` / `first_down_probability` | Include the loss and breakaway chances (so previews, the Hard AI, and the blind estimate value big plays). |
| `FootballPlayResult` | New `breakaway: bool` (true only when the breakaway's yards survive to the final result; §6). |

### 1.5 How bonuses and caps meet breakaways

| Effect | Applies to the normal gain | Applies to a breakaway |
|---|---|---|
| Coach-upgrade family yardage multiplier (Vertical Threat, Pattern-Match Shell) | Yes, as today (after additive perks, before the 25 cap) | **No** (recommended): the breakaway range is fixed. Because a breakaway takes the larger of the two gains, a boosted normal gain is never lost. |
| Additive perk and coach yards (Checkdown, Downhill, Ground and Pound, Air Raid...) | Yes | Same as above: only through the "larger of" rule. |
| Orbit Breakaway (+8) | Yes, on a non-breakaway Screen | No (the play already broke away). |
| Fall Forward | Turns a loss or a sub-1-yard Inside Run into 1 yard | — |
| **Defensive caps** (Contain 6 on Screens vs a D-line call; Deep Lock 10 on any catch vs a Deep call) | Yes | **Yes** (recommended): "defensive caps win" stays the one rule. This makes Contain and Deep Lock the big-play insurance perks. Decision 1. |
| Hold the Line, Last Line, Move the Sticks, Pylon Reach (spot perks) | Yes | Yes. Last Line can stop a breakaway touchdown at the 1. |

## 2. Named cards (36 plays)

**In short.** Six per family, each family led by its basic starter card.
24 cards keep their card ID (and go to the family that matches their real
play type); 12 are new. Base yards are the card's normal-gain center with
equal players (offsets inside a family are today's offsets); clocks are
today's clocks, minus 5 seconds for every run.

| Family | Card ID | Name | Base yards | Clock (s) | ID status |
|---|---|---|---|---|---|
| Toss Run | `toss_run` | **Toss Run** (basic) | 6.4 | 22 | new |
| Toss Run | `power_toss` | Power Toss | 6.8 | 24 | kept (was RB Run) |
| Toss Run | `jet_sweep` | Jet Sweep | 6.2 | 17 | kept (was RB Run) |
| Toss Run | `pitch_sweep` | Pitch Sweep | 6.6 | 20 | new |
| Toss Run | `stretch_toss` | Stretch Toss | 7.0 | 23 | new |
| Toss Run | `crack_toss` | Crack Toss | 7.2 | 25 | new |
| Option | `read_option` | **Read Option** (basic) | 6.7 | 22 | new |
| Option | `zone_read` | Zone Read | 6.9 | 21 | new |
| Option | `speed_option` | Speed Option | 7.5 | 23 | new |
| Option | `qb_sneak` | Quarterback Sneak | 5.1 | 17 | kept (was RB Run) |
| Option | `bootleg_keeper` | Bootleg Keeper | 7.3 | 24 | kept (was Play-Action) |
| Option | `qb_keeper_pa` | Keeper off Play-Action | 7.1 | 23 | kept (was Play-Action) |
| Inside Run | `rb_run` | **Inside Run** (basic) | 5.8 | 21 | kept |
| Inside Run | `inside_zone` | Inside Zone | 6.0 | 20 | kept |
| Inside Run | `counter_run` | Counter Run | 6.6 | 23 | kept |
| Inside Run | `power_run` | Power Run | 6.4 | 22 | new |
| Inside Run | `trap_run` | Trap Run | 6.2 | 18 | new |
| Inside Run | `draw_play` | Draw Play | 6.3 | 21 | new |
| Screen Pass | `screen_pass` | **Screen Pass** (basic) | 5.7 | 24 | kept |
| Screen Pass | `bubble_screen` | Bubble Screen | 6.2 | 19 | kept |
| Screen Pass | `tunnel_screen` | Tunnel Screen | 6.4 | 23 | kept |
| Screen Pass | `rb_screen` | Running Back Screen | 6.0 | 22 | kept |
| Screen Pass | `wr_screen` | Wide Receiver Screen | 6.3 | 20 | kept |
| Screen Pass | `delay_screen` | Delay Screen | 6.8 | 27 | kept |
| Play-Action Pass | `pa_pass` | **Play-Action Pass** (basic) | 6.7 | 28 | kept |
| Play-Action Pass | `boot_flood` | Boot Flood | 7.9 | 30 | kept |
| Play-Action Pass | `post_wheel` | Post-Wheel | 8.7 | 31 | kept |
| Play-Action Pass | `pa_crosser` | Play-Action Crosser | 8.1 | 29 | kept |
| Play-Action Pass | `pa_dig` | Play-Action Dig | 7.7 | 28 | new |
| Play-Action Pass | `max_protect_shot` | Max-Protect Shot | 8.9 | 32 | new |
| Deep Pass | `deep_pass` | **Deep Pass** (basic) | 11.2 | 28 | kept |
| Deep Pass | `go_route` | Go Route | 11.7 | 32 | kept |
| Deep Pass | `post_route` | Post Route | 12.2 | 32 | kept |
| Deep Pass | `corner_route` | Corner Route | 12.4 | 33 | kept |
| Deep Pass | `double_move` | Double Move | 12.7 | 35 | kept |
| Deep Pass | `go_ball` | Go Ball | 13.2 | 34 | kept |

**Retired IDs (12):** the whole Short Pass family (`short_pass`, `quick_out`,
`slot_slant`, `stick_concept`, `rb_angle`, `quick_hitch`) and the whole Medium
Pass family (`medium_pass`, `deep_dig`, `dig_route`, `curl_comeback`,
`seam_pass`, `crossing_route`). Their saved copies convert by §7.

**New IDs (12):** `toss_run`, `pitch_sweep`, `stretch_toss`, `crack_toss`,
`read_option`, `zone_read`, `speed_option`, `power_run`, `trap_run`,
`draw_play`, `pa_dig`, `max_protect_shot`.

Cards whose ID is kept but whose family changes get new one-line descriptions
(for example Bootleg Keeper: "The quarterback fakes the handoff, rolls out,
and keeps it."; Running Back Screen keeps its text). Draft descriptions for the
12 new cards go in with the build.

## 3. Defense calls (24 schemes)

**In short.** Every scheme keeps its card ID and its two defensive positions.
The four families whose names survive keep their defensive pairs; Toss Run
takes over the old Short Pass defensive pair (LB + CB) and Option the old
Medium Pass pair (S + D-line). So the old Short schemes now stop Toss Runs and
the old Medium schemes now stop Option. Five names stop fitting and are
renamed. Cards keep the "STOPS <FAMILY>" wording: "STOPS TOSS RUN", "STOPS
OPTION", and so on.

| Stops | Defense | Card ID | Name | Change |
|---|---|---|---|---|
| Toss Run | LB + CB | `short_pass` | **Edge Force** (basic) | renamed from Under Coverage |
| Toss Run | LB + CB | `nickel_under` | **Nickel Force** | renamed from Nickel Under |
| Toss Run | LB + CB | `two_man_under` | **Corner Crash** | renamed from Two-Man Under |
| Toss Run | LB + CB | `hot_blitz` | Hot Blitz | now stops Toss Run (was Short) |
| Option | S + D-line | `medium_pass` | **QB Spy** (basic) | renamed from Pressure Shell |
| Option | S + D-line | `fire_zone_blitz` | Fire-Zone Blitz | now stops Option (was Medium) |
| Option | S + D-line | `two_high_pressure` | **Alley Fill** | renamed from Two-High Pressure |
| Option | S + D-line | `three_deep_blitz` | Three-Deep Blitz | now stops Option (was Medium) |
| Inside Run | D-line + LB | `rb_run` | Run Fit (basic) | unchanged |
| Inside Run | D-line + LB | `goal_line_front` | Goal-Line Front | unchanged |
| Inside Run | D-line + LB | `spill_front` | Spill Front | unchanged |
| Inside Run | D-line + LB | `bear_front` | Bear Front | unchanged |
| Screen Pass | D-line + CB | `screen_pass` | Screen Read (basic) | unchanged |
| Screen Pass | D-line + CB | `perimeter_check` | Perimeter Check | unchanged |
| Screen Pass | D-line + CB | `man_press` | Press Man | unchanged |
| Screen Pass | D-line + CB | `screen_blitz` | Screen Blitz | unchanged |
| Play-Action Pass | S + LB | `pa_pass` | Play-Action Read (basic) | unchanged |
| Play-Action Pass | S + LB | `read_react` | Read and React | unchanged |
| Play-Action Pass | S + LB | `robber_coverage` | Robber Coverage | unchanged |
| Play-Action Pass | S + LB | `sinking_zone` | Sinking Zone | unchanged |
| Deep Pass | S + CB | `deep_pass` | Deep Coverage (basic) | unchanged |
| Deep Pass | S + CB | `cover_two_shell` | Cover Two Shell | unchanged |
| Deep Pass | S + CB | `quarters_coverage` | Quarters Coverage | unchanged |
| Deep Pass | S + CB | `prevent_coverage` | Prevent Coverage | unchanged |

Why these defensive pairs fit: corners force the edge and linebackers scrape
against a toss; the D-line takes the dive and a safety fills the alley against
the option; the interior front (D-line + LB) stuffs inside runs; the D-line
retreats and corners rally on screens; linebackers and safeties read the fake
on play-action; safeties and corners cover deep.

Every scheme description is rewritten to name its family (today's say "RB Run
family", "Medium Pass family", and so on). Because no scheme changes its pair,
defensive player perks keyed to a scheme family follow their pair unchanged
(D1 keeps Run Fit's family, C2's Screen schemes, C5's Deep schemes, S2's old
Medium schemes now Option).

## 4. Starter decks

| Side | Today | Proposal |
|---|---|---|
| Offense | Inside Run, Screen Pass, Play-Action Pass, Short Pass, Medium Pass, Deep Pass | `toss_run` Toss Run, `read_option` Read Option, `rb_run` Inside Run, `screen_pass` Screen Pass, `pa_pass` Play-Action Pass, `deep_pass` Deep Pass |
| Defense | Run Fit, Screen Read, Play-Action Read, Under Coverage, Pressure Shell, Deep Coverage | Same six IDs: Edge Force, QB Spy, Run Fit, Screen Read, Play-Action Read, Deep Coverage |

## 5. Everything keyed to a family

**In short.** Most family-keyed rules follow their contributor pair, which
rarely changes meaning. The ones that do change meaning are flagged
**Changed**. Card lines are within 60 characters and come only from
`src/ui/football_player_perks.py` (players) and `src/ui/football_coach_perks.py`
(coaches); the build also rewrites each full-rules line to match.

### 5.1 Player perks (offense)

| Perk (player) | Today | Proposal | Card line (≤60) | Note |
|---|---|---|---|---|
| Q1 Mesh Read (Mesh Reader, QB+RB) | Completed PA: pull an RB Run card | A non-turnover **Toss Run of 4+ yards** pulls a **Play-Action** card (1/drive) | Toss Run of 4+ yds: pull a Play-Action card (1/drive) | **Changed:** the QB+RB family is now a run, so the run sets up the play-action. |
| Q3 Hurry-Up Captain (QB+WR) | QB completions (PA, Medium, Deep) in the final 3:00 use 8 s | **Any** completed pass (Deep, Screen, Play-Action) | Final 3:00 of a half: completions use 8 seconds | **Changed (wider):** the QB now contributes to only one pass family. |
| Q4 Shot Setup, W2 Contested Catch | Deep | Deep | unchanged | — |
| Q2 Option Ledger, Q5, Q6, W1 Hot Route, O6 | No family key | unchanged | unchanged | Option Ledger still counts four different families in a drive. |
| R1 Checkdown (RB+QB) | After a QB incompletion, next RB play (Run, PA, Short) +2 | After **any** incompletion, next RB play (Toss, Screen, Inside) +2 | After an incompletion: next RB play +2 yards | **Changed (wider):** same reason as Q3. |
| R2 Keep Read (Option Keeper, RB+QB) | PA on 3rd/4th or 2-pt: no incompletion/INT roll | **Toss Run** on 3rd/4th or a 2-pt try: no loss roll and no fumble (1/half) | Toss Run on 3rd/4th or 2-pt: no loss or fumble (1/half) | **Changed:** the pair's family is a run now. Still the safe money-down and two-point call. The AI goes for two with an unused Keep Read and a Toss Run card. |
| R3 Orbit Breakaway (RB+WR) | Completed Short: 25% chance of +8 (1/half) | Completed **Screen**, not already a breakaway: 25% chance of +8 (no 25-yard cap) | Completed Screen: 25% chance of +8 yards (1/half) | Same pair. Decision 7 offers a true breakaway instead. |
| R4 Outlet Repeat (RB+WR) | Short first down: keep the card | **Screen** first down | Screen first down: keep the card (1/drive) | Same pair. |
| R5 Downhill (RB+O-line) | RB Run after an RB play (Run, PA, Short) | **Inside Run** after an RB play (Toss, Screen, Inside); +2 when that play was a run | Inside Run after an RB play: +1 yard (+2 after a run) | Same pair. |
| R6 Fall Forward (RB+O-line) | RB Run under 1 yard gains 1 | **Inside Run** under 1 yard (including a tackle for loss) gains 1 | Inside Run under 1 yard gains 1 instead (1/drive) | Same pair; fires more now that runs can lose yards. |
| W3 Move the Sticks (Chain Mover, WR+RB) | Short catch ≤2 shy | **Screen** catch ≤2 shy | Screen catch 2 yds or less shy: move the chains (1/half) | Same pair. |
| W4 Motion Jump | First WR snap (Screen, Short, Deep) | First WR snap (Deep, Screen, Play-Action) | unchanged | Text list only. |
| W5 Pylon Reach | WR catch | WR catch (the WR is in all three passes now) | unchanged | — |
| W6 Release Read (WR+O-line) | Screen of 8+ yds | **Play-Action** of 8+ yds | Play-Action of 8+ yds: rival swaps a random scheme (1/drive) | Same pair (WR+O-line is now Play-Action). |
| O1 Pass Pro (O-line+QB) | First **QB** interception each game | First interception each game (any pass) | First interception each game is incomplete instead | **Changed (wider):** the QB throws only Deep now. |
| O2 Tempo Read (O-line+QB) | Medium first down: draw 1 | **Option** first down: draw 1 | Option first down: draw 1 (1/drive) | Same pair; a run perk now. |
| O3 Four-Minute Drill (O-line+RB) | RB Runs +10 s when leading in half 2 | **Inside Runs** +10 s | Leading in 2nd half: Inside Runs use +10 seconds | Same pair. |
| O4 Pull Lead | O-line plays (Run, Screen, Medium) | O-line plays (Option, Inside Run, Play-Action) | unchanged | Text list only. |
| O5 Screen Wall (Screen Setter, O-line+WR) | Completed Screen: rival D-line −8 this drive | Completed **Play-Action**: same effect; the D-line contributes to rival Inside Run, Screen, and Option calls | Completed Play-Action: rival D-line −8 power this drive | Same pair. **Names no longer fit:** decision 6 (rename the perk and the player type). |

### 5.2 Player perks (defense)

| Perk | Today | Proposal | Card line (≤60) | Note |
|---|---|---|---|---|
| D1 Hold the Front (DL+LB) | Run-scheme drive ends without a TD: keep it | **Inside Run** call (same cards) | Inside Run call ends a drive without a TD: keep it | Same pair. |
| D2 Edge Set | D-line schemes (Run, Screen, Medium) | (Inside Run, Screen, Option) | unchanged | Text list only. |
| D3 Contain (DL+CB) | Screens vs D-line schemes: max 6 | Same, Screen by name (now RB+WR); **caps breakaways too** | Screens vs your D-line calls gain at most 6 yards | Decision 1. |
| D6 Stunt Sack (DL+S) | **QB** incompletion vs a D-line scheme: sack | **Any** incompletion vs a D-line call | Incompletion vs your D-line call: sack, −5 (1/drive) | **Changed (wider):** same reason as Q3. |
| L2 Captain's Adjustment | Rival **RB Run** first down | Rival first down on **any run** | unchanged ("Rival run first down: ...") | **Changed (wider):** runs are half the families now. |
| C2 Force & Fold (CB+DL) | Your Screen schemes also stop RB Runs | Your Screen calls also stop **Toss Runs** | Your Screen defenses also stop Toss Runs | **Changed:** an edge run fits a corner-led call; Run Stop's −2 still doesn't apply. |
| C3 Nickel Lock | CB schemes (Screen, Short, Deep) | (Toss Run, Screen, Deep) | unchanged | Text list only. |
| C4 Bracket (CB+LB) | Rival Short incompletion | Rival **Screen** incompletion | Screen incompletion: rival discards a play (1/game) | Same offensive pair; rarer (screens miss 14%, not 29%). |
| C5 Deep Lock (CB+S) | Catches vs your Deep call: max 10 | Same; **caps breakaways too** | unchanged | Decision 1. |
| C6 Bait & Jump | Deep | Deep | unchanged | — |
| S2 Safety Blitz (S+DL) | 2nd/3rd-down pass vs **Medium** scheme | Same cards, now the **Option** call | 2nd/3rd-down pass vs Option call: +10% inc, +2 on catch | Same pair; reads as a gamble: the call is set for the option, the blitz hits passes. |
| S3 Downhill Fill (S+LB) | Rival **RB Run** vs a safety scheme | Rival **Inside Run** vs a safety call (Play-Action, Option, Deep) | Inside Run vs your S call: safety +10 power | Same pair. Any run fired 9.5 times a game (§8.5, decision 9). |
| All others (D4, D5, L1, L3-L6, C1, S1, S4-S6) | No family key | unchanged | unchanged | — |

Fire rates before and after are in §8.5; perks whose tier moves are listed
there.

### 5.3 Coach perks

| Coach perk | Today | Proposal | Card line |
|---|---|---|---|
| Ground and Pound | First **RB Run** each drive +3 | First **run** each drive (Toss, Option, or Inside) +3 | First run each drive: +3 yards |
| Run Stop | RB Run vs the RB Run scheme −2 | Any run stopped by its own call −2 (Toss vs a Toss call, and so on) | Stopped runs: −2 yards |
| Coverage, Pressure / Blitz | Stopped passes +5 pp | Unchanged (three pass families now) | unchanged |
| Air Raid, Pro Style, Ball-Hawk | Passes / INT returns | Unchanged | unchanged |
| Option / Spread | +1 yard on fourth down | Unchanged. **Name clash:** its position modifiers (RB +20%, WR +10%, QB −10%) make Option its *weakest* family. Decision 8. | unchanged |

Coach position modifiers are unchanged, so each coach's strongest family
moves with the pairs: Ground and Pound → Inside Run, Air Raid → Deep, Pro
Style (QB +20%, O-line +10%) → **Option** (a run, while its perk rewards
passes), Option / Spread → Screen, Run Stop → the Inside Run call. Decision 8
covers the two mismatches.

### 5.4 Coach upgrades

| Upgrade | Today | Proposal |
|---|---|---|
| Vertical Threat (`vertical_threat`) | Deep +10% yards | Unchanged (normal gain only, §1.5). |
| Pattern-Match Shell (`pattern_match`) | −10% to rival Medium yards when your call is Medium | Re-keyed to **Option** (the same S + D-line calls). Suggested rename: "Option Fit Clinic" (ID kept). |

No other coach upgrade or bonus card is keyed to a family (Offensive Draw,
Defensive Draw, Opponent Discard, the two Draw & Discard cards, and Challenge
are family-free).

### 5.5 AI

| Area | Change |
|---|---|
| AI drafting (`_perk_families`, `_coach_families`, `draft_weight`) | No code change: it reads `FOOTBALL_PLAY_MATCHUPS` / `FOOTBALL_SCHEME_MATCHUPS`, so "perks fitting the coach pair's deck families" follows the new pairs automatically. |
| AI deck building (`generate_opponent_decks`) | No code change: it weights families by roster strength from the same tables. |
| Standard play choice (`_situational_play_score`) | Re-keyed table (used in the prototype): base Inside 0.9, Toss 0.7, Screen 0.7, Play-Action 0.5, Option 0.4, Deep 0.2; 8+ to go: Play-Action and Deep +1.2, Option +0.3, Inside −0.8, Toss −0.4; 2 or less: Inside +1.0, Option +0.8, Toss +0.3, Deep −1.0; 3rd/4th & 6+: Play-Action and Deep +0.8; inside the 10: Inside +0.8, Option +0.6, Screen +0.3, Deep −0.8; late and trailing: Deep +1.8, Play-Action +1.0; late and leading: Inside +1.0, Toss +0.6, Deep −0.8. |
| AI defense guess (`_likely_offensive_play_score`) | 2 or less: Inside Run and Option calls; 8+ or 3rd & 6+: Play-Action and Deep calls; inside the 10: Inside Run and Option calls. |
| Hard play score | No code change: it uses the blind estimate, which now includes losses and breakaways. |
| Keep Read two-point choice (`_keep_read_play`) | Looks for a Toss Run card instead of Play-Action. |
| Early field goal, fourth down, Green Dog, Read Keys | Unchanged. |

### 5.6 Interface and text

| Place | Change |
|---|---|
| `FootballCardFamily.label` and the scouting line | New labels ("SCOUTING · HOUNDS LEAN TOSS RUN"); the line's rule (most-owned family in the whole deck) is unchanged. |
| Card art (`football_card_art.py`) | The 12 tiles show contributor codes ("QB+RB", "LB+CB"), and no pair changes, so **no new art**: rename the files by pair (for example `offense_qb_rb.png`, `defense_lb_cb.png`) and point each new family at its pair's tile. |
| Run/pass colors: field lines, card bands, result-screen rushing/passing yards (`play_family_kind`, `football_result_stats.py`) | `play_family_kind` uses `RUN_FAMILIES`, so Toss and Option draw red and count as rushing. |
| Hand tooltip (`football_match_hand.py`) | "Fumble" wording for all three runs (today only RB Run). Expected yards already include big plays through the blind estimate. Optional extra line "BIG PLAY 4%" is decision 10. |
| Outcome strip and Play Log (`football_match_events.py`) | New callouts: "BREAKAWAY! +47" when `breakaway` is set; a run that loses yards reads as today ("LOSS OF 3"). Never "STOPPED" for the rival's call (§6). |
| How to Play (`how_to_play.py`) | "Offense vs defense" gains one sentence: "There are three kinds of runs and three kinds of passes. Any play can break loose for a big gain; deep passes do it most." |
| Tips (`football_tips.py`) | No change needed. |
| Shop and Playbook | Names and descriptions come from the catalogs; the "STOPS <FAMILY>" line comes from the label. |
| AGENTS.md, SYSTEM_MAP.md, FUTURE_WORK.md, docs/player-perks-proposal.md | Six-family rule rewritten (families, run/pass, Ground and Pound and Run Stop wording, Ball-Hawk unchanged); perk tables noted as re-keyed by this proposal. |

## 6. Secret defense

**In short.** Nothing new reveals the AI's call.

- **Blind estimates.** Loss and breakaway chances depend on whether the call
  stops the play, but `calculate_blind_play_estimate` already averages
  `calculate_match_play_estimate` over the defender's owned calls, so the
  "YDS LIVE" numbers, tooltips, and AI offense stay blind with no extra code.
- **Breakaway callouts.** A breakaway can happen against any call (halved when
  stopped), so seeing one proves nothing, just like a long gain today. One
  leak to close: if the AI's hidden Contain or Deep Lock caps a breakaway, a
  "BREAKAWAY" callout on a 6- or 10-yard gain would reveal the cap and so the
  call. Rule: the event's `breakaway` flag is set only when the breakaway's
  yards survive to the final result; a capped breakaway is recorded and shown
  as an ordinary play. The Play Log, replays, and drive chart use the same
  flag.
- **Option losses.** A big Option loss hints at a stop, exactly as a short gain
  does today. The callout says "LOSS OF N", never "STOPPED", and the Option's
  extra stopped fumble chance shows only as a fumble.
- **Perk visibility.** `scheme_keyed_defense` keeps its lists; re-keyed perks
  keep their class (C2 Force & Fold, D1, D3, C5, S2, S3, L2 stay hidden when the
  call is the AI's). Read Keys still shows its owner the rival's hand.

## 7. Saves

**In short.** Save format 7 with one dict-only step, `_migrate_6_to_7`, that
rewrites retired play IDs to their replacements. Copy IDs never change,
scheme IDs never change, and an old save loads and keeps playing. Nothing is
deleted; a save that fails is moved aside as today.

### 7.1 Old → new card IDs

Kept IDs (24 plays, all 24 schemes) are unchanged. The 12 retired plays map
to the family that now owns their contributor pair (Short's RB + WR → Screen;
Medium's QB + O-line → Option), except the basic Short Pass, which becomes
the new basic Toss Run so every saved deck still holds one basic card per
family like a new run.

| Old ID | Old card | New ID | New card | Why |
|---|---|---|---|---|
| `short_pass` | Short Pass | `toss_run` | Toss Run | basic for basic (decision 3) |
| `quick_out` | Quick Out | `bubble_screen` | Bubble Screen | RB + WR, quick outside throw |
| `slot_slant` | Slot Slant | `wr_screen` | Wide Receiver Screen | RB + WR, receiver target |
| `stick_concept` | Stick Concept | `tunnel_screen` | Tunnel Screen | RB + WR |
| `rb_angle` | Running Back Angle | `rb_screen` | Running Back Screen | RB + WR, back target |
| `quick_hitch` | Quick Hitch | `delay_screen` | Delay Screen | RB + WR |
| `medium_pass` | Medium Pass | `read_option` | Read Option | basic for basic, QB + O-line |
| `dig_route` | Dig Route | `zone_read` | Zone Read | QB + O-line |
| `deep_dig` | Deep Dig | `speed_option` | Speed Option | QB + O-line, bigger card |
| `curl_comeback` | Curl-Back | `qb_keeper_pa` | Keeper off Play-Action | QB + O-line |
| `seam_pass` | Seam Pass | `bootleg_keeper` | Bootleg Keeper | QB + O-line |
| `crossing_route` | Intermediate Cross | `speed_option` | Speed Option | QB + O-line, bigger card |

### 7.2 What the step rewrites

Every place a play card ID is stored (no generic string search, because copy
IDs such as `human:offense:short_pass:1` contain old IDs and must stay):

- **Decks:** every `[copy_id, card_id]` in the shop's `offensive_deck` and in
  the four match decks' `owned` lists (the match state and the simulator's
  saved Challenge snapshot). Hands and piles store copy IDs only, so they
  are untouched and stay consistent.
- **Shop:** `offers` entries, `purchased` pairs, and
  `purchased_play_schemes_today`, all as `play:<id>`. Two old entries that
  merge into one ID collapse in the sets; duplicate offers are allowed today.
- **Match events:** the event `action` (`["offense", <id>]`), the event
  `card_id`, and the play result's `offensive_play`.

### 7.3 A match in progress

It continues under the new rules from the next decision. Recorded events keep
their yards, scores, clocks, and perk activations. Perk history is rebuilt
from events with the new families, so a few drive-scoped checks can read
differently for the rest of that drive (for example Option Ledger's family
count, or Downhill's "previous snap was a run"); limits already spent stay
spent because they come from recorded activations. Event descriptions and
perk-effect text already in the Play Log keep their old wording. The AI's
deck for that game converts like any deck; later games are generated from the
new catalog. The round trip after migration is deterministic, so a migrated
run that is saved and restored continues identically.

### 7.4 Tests the step needs

A version 6 fixture with every retired ID in a deck, an offer, a purchase,
and a mid-match event (hand, piles, Challenge snapshot) loads, plays on, and
round-trips; copy IDs are unchanged; a damaged or newer save is still moved
aside or refused as today.

## 8. Balance results

**In short.** With the recommended model, combined points fall **10.9%** and
yards per snap **8.7%**, at every difficulty, while the win rates between
difficulties stay where they are. Big plays appear (about 2.2 gains of 20+
yards and 0.7 of 40+ per game, from none). Runs and passes average within
0.2 yards per call once turnovers are counted, and Deep Pass is the
highest-yield, least consistent call.

**Method.** `scripts/prototype_play_rebalance.py` runs the same seeded games
as `scripts/measure_football_balance.py` (Team A Standard against Easy,
Standard, and Hard, 300 games each, seed 20261114, player perks on, both
teams drafting and building decks from the patched catalog) and adds yards,
turnover, and big-play counts. "Today" is the current code; "proposal" is the
model in §1-§5 (all perk re-keys in §5 except R2's "no loss" part and R5's
"+2 after a Toss Run", which are minor; Downhill Fill was measured with any
run, before decision 9 narrowed it to Inside Run). The prototype has been
deleted; to measure the built game, run:

```bash
.venv/bin/python scripts/measure_football_balance.py --skip-plays
```

Differences under about 1 point a game or 0.1 yards a snap are within the
seed noise at 300 games.

### 8.1 Full games: before and after

| Opponent | Team A win rate | Points A; B | Combined points | Yards / snap | Snaps / game | Turnovers / game (INT; fumble) | 20+ gains / game | 40+ gains / game | TDs of 20+ yds / game |
|---|---|---|---|---|---|---|---|---|---|
| Easy, today | 0.703 | 19.91; 14.00 | 33.91 | 6.03 | 83.3 | 1.50 (1.30; 0.20) | 0.15 | 0.00 | 0.01 |
| Easy, proposal | 0.677 | 17.73; 12.83 | 30.55 | 5.63 | 83.3 | 1.51 (0.85; 0.66) | 2.31 | 0.73 | 0.47 |
| Standard, today | 0.470 | 18.07; 18.57 | 36.64 | 6.27 | 83.7 | 1.49 (1.33; 0.16) | 0.26 | 0.00 | 0.01 |
| Standard, proposal | 0.507 | 16.52; 16.38 | 32.90 | 5.68 | 84.1 | 1.68 (0.99; 0.69) | 2.20 | 0.65 | 0.47 |
| Hard, today | 0.290 | 15.36; 22.37 | 37.73 | 6.44 | 84.1 | 1.57 (1.42; 0.15) | 0.22 | 0.00 | 0.01 |
| Hard, proposal | 0.287 | 12.88; 20.18 | 33.06 | 5.81 | 84.3 | 1.70 (0.98; 0.72) | 2.22 | 0.67 | 0.49 |
| **Average change** | — | — | **36.09 → 32.17 (−10.9%)** | **6.25 → 5.71 (−8.7%)** | 83.7 → 83.9 | 1.52 → 1.63 | 0.21 → 2.24 | 0 → 0.68 | 0.01 → 0.48 |

Turnovers per game rise slightly: fewer interceptions (fewer passes) but more
fumbles (half the calls are runs, and stopped Options fumble 5%). The
longest gain seen in 900 games went from 25.3 to 77.8 yards. About 2.7 plays a
game break away (some are capped by Contain or Deep Lock, or stopped short of
20 by the goal line).

### 8.2 Per family in games (all difficulties)

Yards per call count incompletions and turnovers as zero gain.
"Turnover-adjusted" subtracts 45 yards per turnover (a rough field-position
cost), the fairer run-vs-pass comparison.

| Family | Share of calls | Yards / call | Incompletion | Turnover | Loss of yards | 20+ | 40+ | TD per call | Turnover-adjusted yards |
|---|---|---|---|---|---|---|---|---|---|
| Toss Run | 12% | 5.41 | — | 1.8% | 12% | 2.4% | 0.5% | 5.7% | 4.60 |
| Option | 16% | 5.90 | — | 2.5% | 14% | 2.4% | 0.8% | 7.4% | 4.78 |
| Inside Run | 17% | 5.42 | — | 1.2% | 9% | 1.6% | 0.2% | 7.4% | 4.88 |
| **Runs** | **45%** | **5.58** | — | **1.8%** | | | | | **4.75** |
| Screen Pass | 15% | 5.39 | 14% | 1.2% | 4% | 1.8% | 0.3% | 4.8% | 4.85 |
| Play-Action Pass | 21% | 5.25 | 29% | 2.0% | 3% | 2.6% | 0.8% | 2.4% | 4.35 |
| Deep Pass | 19% | **6.74** | 44% | 2.7% | 2% | **4.9%** | **1.9%** | 3.6% | **5.53** |
| **Passes** | **55%** | **5.79** | | **2.0%** | | | | | **4.91** |

Today, for comparison: RB Run 3.33 yards a call (15% of calls), Screen 4.99,
Play-Action 6.34, Short 6.64, Medium 7.02, Deep 8.16; runs were far behind
passes, and no family produced a 40+ gain. Play-Action's low touchdown rate
is situational (the AI calls it on long yardage, not in the red zone).

### 8.3 The trade-off: points vs yards per snap

Points fall faster than yards per snap, because breakaways inflate the
average while tackles for loss and incompletions stall more drives; and runs
(no 5-second incompletions) would cut the snap count unless run clocks are
shortened. The one global dial (`OFFENSIVE_BASELINE_YARDAGE_BONUS`, here as
yards added to every card) moves both together:

| Model (300 games each) | Combined points (avg) | Change | Yards / snap | Change | Snaps / game |
|---|---|---|---|---|---|
| Today | 36.09 | — | 6.25 | — | 83.7 |
| Run clocks −5 s, all cards −0.4 yd | 29.34 | −18.7% | 5.38 | −13.9% | 83.6 |
| Run clocks −5 s, all cards −0.2 yd | 31.42 | −12.9% | 5.64 | −9.8% | 83.6 |
| **Run clocks −5 s, recommended (§2 values)** | **32.17** | **−10.9%** | **5.71** | **−8.7%** | **83.9** |
| Run clocks −5 s, all cards +0.2 yd | 33.23 | −7.9% | 5.84 | −6.6% | 84.0 |
| Clocks unchanged, all cards +0.6 yd | 32.06 | −11.2% | 6.16 | −1.5% | 76.0 |

With the shorter run clocks both goals land within about 1.5 points of 10%
(recommended, decision 5). Without them, points can hit −10% only with
yards per snap almost unchanged, because a game has ~8 fewer snaps; matches
would get shorter, which helps the run-length goal but is a different kind of
"harder". If you want exactly −10% on yards per snap, the −0.2 row gets it at
the cost of −13% points.

### 8.4 Yardage distribution per family (single snaps)

Equal 50-power players, own 25, 1st & 10, 6,000 snaps per row, every card in
the family equally (measured with the cards 0.2 yards lower than §2, so add
about 0.15 to the means). "Loss" counts any negative non-turnover result;
an incompletion counts as 0.

| Family, call | Mean | Incomplete | Turnover | Loss | 10th | 25th | Median | 75th | 90th | 99th | 20+ | 40+ | Breakaway |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Toss Run, open | 6.70 | — | 1.8% | 7.6% | 2.5 | 4.1 | 6.2 | 8.4 | 9.7 | 40.5 | 3.5% | 1.1% | 4.1% |
| Toss Run, stopped | 2.97 | — | 2.4% | 18.6% | −2.2 | 0.4 | 2.7 | 5.0 | 6.4 | 33.0 | 1.8% | 0.5% | 2.1% |
| Option, open | 7.11 | — | 2.4% | 7.5% | 1.1 | 4.2 | 6.6 | 9.0 | 10.7 | 44.0 | 3.6% | 1.5% | 4.1% |
| **Option, stopped** | **0.88** | — | **5.5%** | **44.8%** | −3.5 | −1.9 | 0.0 | 3.1 | 5.0 | 23.4 | 1.1% | 0.5% | 1.3% |
| Inside Run, open | 6.00 | — | 1.3% | 5.9% | 3.4 | 4.4 | 5.8 | 7.3 | 8.2 | 33.1 | 2.0% | 0.5% | 2.4% |
| Inside Run, stopped | 2.56 | — | 2.1% | 11.7% | −1.3 | 1.0 | 2.6 | 4.1 | 5.1 | 18.8 | 1.0% | 0.2% | 1.2% |
| Screen, open | 5.83 | 14.6% | 1.1% | 0% | 0.0 | 2.7 | 5.2 | 7.9 | 9.4 | 38.3 | 2.5% | 0.8% | 3.0% |
| Screen, stopped | 2.72 | 19.1% | 1.5% | 12.1% | −0.2 | 0.0 | 1.8 | 4.5 | 6.2 | 24.8 | 1.2% | 0.5% | 1.4% |
| Play-Action, open | 6.25 | 30.5% | 2.0% | 0% | 0.0 | 0.0 | 5.8 | 9.1 | 11.2 | 44.4 | 3.4% | 1.6% | 3.4% |
| Play-Action, stopped | 3.43 | 34.7% | 2.1% | 1.1% | 0.0 | 0.0 | 2.2 | 5.6 | 7.7 | 29.9 | 1.4% | 0.7% | 1.4% |
| Deep, open | **7.83** | 46.4% | 2.4% | 0% | 0.0 | 0.0 | 5.9 | 12.6 | 16.7 | 64.6 | **4.5%** | **3.1%** | **4.5%** |
| Deep, stopped | 4.99 | 49.9% | 2.6% | 0% | 0.0 | 0.0 | 0.0 | 8.8 | 12.9 | 45.7 | 2.0% | 1.3% | 2.0% |

Today every family's 10th-to-90th percentile spans about 2 yards around its
mean (for example Deep, open: 12.9 / 13.8 / 14.6 on catches) and the 99th
percentile never passes 16 yards. Option is the best open run (7.1) and the
worst stopped call in the game (0.9, 45% losses, 5.5% fumbles). Deep has the
highest mean, the most misses, and the most and longest big plays. A
breakaway from the own 25 reaches the end zone only at 75 yards, so single-snap
TDs are rare here; in games, drives start closer and 0.48 touchdowns of 20+
yards happen per game.

### 8.5 Player-perk fire rates

Fires per carrying team per game, today vs proposal (same seeds, from
`measure_football_balance.py`'s perk table). Only perks whose rate moved
noticeably are listed; the rest stayed within ±0.5.

| Perk | Tier | Today | Proposal | Comment |
|---|---|---|---|---|
| S3 Downhill Fill | frequent | 3.69 | **9.53** | Any run vs a safety call is too often; decision 9 now recommends Inside Run only for this perk. |
| L2 Captain's Adjustment | frequent | 2.05 | 4.04 | Any-run first down; still once per drive. Fine. |
| Q1 Mesh Read | moderate | 0.75 | 1.76 | Into its moderate tier. |
| L5 Short Field | moderate | 1.28 | 2.25 | More punts and downs (harder offense). |
| C5 Deep Lock | frequent | 2.28 | **0.76** | Deep catches now usually land under 10 when stopped; falls to rare. Possible fix: cap 8. |
| S2 Safety Blitz | frequent | 3.00 | 1.27 | Fewer passes on 2nd/3rd against the Option call; now moderate. |
| R4 Outlet Repeat | frequent | 2.92 | 1.49 | Screens convert first downs less than Short passes did; now moderate. |
| O2 Tempo Read | frequent | 2.91 | 1.85 | Option first downs; now moderate. |
| D3 Contain | moderate | 1.74 | 0.96 | Fewer capped Screens. |
| C2 Force & Fold | moderate | 0.99 | 0.58 | Toss is called less than RB Run plus sneaks were. |
| C4 Bracket | rare | 0.66 | 0.39 | Screens miss less. |
| Q4 Shot Setup | moderate | 1.75 | 2.55 | Deep misses more often. |
| C1 Keep It Inbounds | frequent | 6.21 | 3.61 | Fewer completions. |

No perk leaves its band far enough to need a change before approval except
Downhill Fill (decision 9) and Deep Lock (decision 13); the tier labels can be
refreshed during the build.

## 9. Open decisions

Each has a recommendation; approve it or pick the alternative.

1. **Defensive caps and breakaways.** Do Contain (6) and Deep Lock (10) cap a
   breakaway? *Recommended: yes* ("defensive caps win" stays one rule).
   Alternative: a breakaway ignores caps.
2. **Breakaway chances and ranges** as in §1.1 (Inside 2.5% / 15-45, Toss 4% /
   15-50, Option 4% / 15-55, Screen 3.5% / 15-50, Play-Action 5% / 20-55, Deep
   9% / 25-75), **lowered when the call stops the family** (halved; Option
   ×0.3). *Recommended: approve as measured.*
3. **Converting retired cards.** *Recommended: by contributor pair* (Short →
   Screen, Medium → Option; basic Short Pass → basic Toss Run), so the
   roster and partner perks a player built around keep working. Alternative:
   by play type (Medium passes → Play-Action passes), which keeps passes as
   passes but moves them to a different pair.
4. **Option when stopped:** −2.5 yards, 28% loss chance (up to 5 yards), 5%
   fumble, breakaway ×0.3. *Recommended: approve.* Softer alternative: −1.5
   yards, 20% loss, 4% fumble.
5. **Run clocks −5 seconds.** *Recommended: yes*; it is what lets points and
   yards per snap both fall ~10% (§8.3) and keeps today's snap count.
   Alternative: keep clocks; points still fall ~10% but yards per snap only
   ~2%, and matches get ~8% shorter (fewer snaps).
6. **Renames.** Schemes: Edge Force, Nickel Force, Corner Crash, QB Spy,
   Alley Fill (§3). Perk and players whose names no longer fit: O5 Screen
   Wall / Screen Setter (now Play-Action) → suggested "Pass Wall" / "Max
   Protector"; R2's player Option Keeper (now a Toss Run perk) → suggested
   "Toss Keeper"; coach upgrade Pattern-Match Shell → "Option Fit Clinic".
   IDs stay. *Recommended: approve, or name your own.*
7. **Orbit Breakaway (R3).** *Recommended: keep +8 yards on a 25% roll* (now
   allowed past 25). Alternative: the 25% roll triggers a full Screen
   breakaway (15-50), much stronger.
8. **Coach mismatches.** Option / Spread is weakest at the Option family; Pro
   Style is strongest at Option while its perk rewards passes. *Recommended:
   leave both for now* and revisit in the difficulty-tuning step (Project plan
   7). Alternatives: rename Option / Spread to "Spread" (ID kept), or adjust
   its modifiers.
9. **Which runs count** for Ground and Pound, Run Stop, Captain's Adjustment,
   and Downhill Fill. *Recommended: any run for the first three; Inside Run
   only for Downhill Fill*, which fired 9.5 times a game with any run (§8.5).
   Alternative: Inside Run only for all four (closer to today's frequency).
10. **Tooltip big-play line** ("BIG PLAY 4%", blind). *Recommended: not now*;
    expected yards already include it.
11. **Perk meaning changes** flagged in §5 (Q1, Q3, R1, R2, O1, D6, C2, L2,
    S3). *Recommended: approve as written.*
12. **Two-point tries** skip the big-play roll. *Recommended: yes.*
13. **Deep Lock (C5)** drops from frequent to rare (2.3 → 0.8 fires a game)
    because stopped Deep catches now usually gain under 10. *Recommended:
    lower its cap to 8 yards*; alternative: leave it and accept the rarer tier.
14. **The 10% target.** Points −10.9% and yards per snap −8.7% (§8.3).
    *Recommended: accept*; the next step's measurement can nudge the one dial
    by ±0.2 yards.

## 10. Build plan

In order; each step keeps the suite green before the next.

1. **Families and catalogs** (`src/engine/football.py`, `football_decks.py`):
   rename `FootballCardFamily` to `TOSS_RUN`, `OPTION`, `INSIDE_RUN`,
   `SCREEN_PASS`, `PA_PASS`, `DEEP_PASS` with new labels (family values are not
   saved); add `RUN_FAMILIES` / `PASS_FAMILIES`; add the 12 new
   `OffensivePlayAction` members and drop the 12 retired ones (kept members
   keep their values); rewrite `OFFENSIVE_PLAY_FAMILIES`,
   `DEFENSIVE_SCHEME_FAMILIES`, `FOOTBALL_PLAY_MATCHUPS`,
   `FOOTBALL_SCHEME_MATCHUPS`; the 36-play and 24-scheme catalogs (§2, §3) with
   descriptions; starter decks (§4). Tests: `test_football_play_catalog.py`,
   `test_football_decks.py`, `test_football_models.py`.
2. **Resolution model** (`football_simulator.py`): `FAMILY_PROFILES`;
   per-card centers with `OFFENSIVE_BASELINE_YARDAGE_BONUS = 0.0` and no
   run/pass adjustment; family spread; per-family risk odds and clamps; the
   Option stop; the big-play roll (§1.3) with `FootballPlayResult.breakaway`
   set only when it survives caps; estimate `expected_yards` and
   `first_down_probability` with losses and breakaways; every `RB_RUN` run
   check → `RUN_FAMILIES`; two-point tries skip the roll. Tests in
   `test_football_simulator.py`: loss and breakaway frequencies (seeded),
   breakaway past 25 and to the goal line, "larger of" rule, caps win,
   Option stopped vs open, two-point unchanged, estimate matches sampling.
3. **Perks and coaches** (`football_simulator.py`, `football_perk_context.py`,
   `football_coaches.py`, `football_shop.py`): every re-key in §5.1-5.4
   (Keep Read also skips the loss roll); `scheme_keyed_defense` lists
   unchanged. Tests: `test_football_player_perks.py` (one case per re-keyed
   perk), `test_football_coach_upgrades.py` (Pattern-Match → Option; the
   multiplier never scales a breakaway).
4. **AI** (`football_ai.py`): situational and likely-play tables (§5.5), Keep
   Read's Toss Run. Tests: `test_football_ai.py`.
5. **Interface** (`src/ui/`): perk and coach wording (§5), new card lines ≤60
   (`test_football_player_perk_text.py`); `play_family_kind`; breakaway
   callout and Play Log line; hand tooltip fumble wording; How to Play
   sentence; card-art file renames and the family map
   (`football_card_art.py`, `scripts/process_football_card_art.py`,
   `test_football_card_art.py`); result stats (`test_football_result_stats.py`).
   Secret defense: `test_secret_defense.py` (a capped breakaway is never
   flagged; blind estimates ignore the call with big plays included).
6. **Save format 7** (`src/persistence/migrations.py`): bump
   `CURRENT_SCHEMA_VERSION`, add `_migrate_6_to_7` (§7), save
   `breakaway` (default false). Tests: `test_run_save.py` (§7.4).
7. **Measurement and docs:** port the prototype's yards-per-snap,
   turnover, and big-play columns into `scripts/measure_football_balance.py`;
   rerun it (300 games each) and check §8 within noise; update AGENTS.md (the
   six-family rule, Ground and Pound / Run Stop wording), SYSTEM_MAP.md,
   FUTURE_WORK.md, and a note in `docs/player-perks-proposal.md`; delete
   `scripts/prototype_play_rebalance.py`.
