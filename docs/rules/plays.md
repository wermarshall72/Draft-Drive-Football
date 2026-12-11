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

* Named cards in a family share contributors, counters, coach and partnership
  interactions, and resolution rules. Offensive variants differ only by name and
  flavor, base yardage, and clock duration.
* Every play and defense-call shop card is Common. Bonus and energy cards have
  their own rarities.
* Keep card IDs stable. Preserve each owned copy's `card_id` and `copy_id` through
  hand, AI, simulation, and event history.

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
* No card tag, tooltip, or WHY text names a setup.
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
* These use it: the human's "YDS LIVE" numbers (two-point tries included), card
  tooltips, and every AI offensive choice (Standard's perk bonus, Hard's play
  score, the two-point card). Fourth-down choices never read it.
* Preview notes keep only perks whose firing does not depend on the call.
* Resolution and engine perk effects (the AI's own Hot Route included) use the real
  call. AI defense (scheme choice, Green Dog) is unchanged by this.
