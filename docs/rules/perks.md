# Players, drafting, perks, and Transfers

Code: `football_player_catalog.py`, `football_perk_context.py`,
`football_estimates.py`, `football_play_resolution.py`, `football_team_builder.py`.
Wording: `src/ui/football_player_perks.py`. Specs, with their recorded decisions:
[player-perks-proposal.md](../player-perks-proposal.md),
[transfers-proposal.md](../transfers-proposal.md).

## Paused until steps 25 and 26

`football_pauses.py` is the one switch (plan step 24A). Read when used, never at import:

* `PLAYER_PERKS_ON` (off until step 25): `FootballPlayerType.perk` is None for everyone, so no
  perk fires for either team, and no screen shows or promises one (draft, Depth Chart, player
  popup, Collection, perk tray, tips). Names, stats, and Transfers with their better stats stay.
* `HEAD_COACH_PERKS_ON` (off until step 26): head coaches give only their bonus
  ([shop.md](shop.md#head-coaches)).
* `PAUSED_SHOP_COACHES`: Small Playbook ([shop.md](shop.md#paused)).

The perk code below is kept working (its tests turn the switch on with the
`player_perks_on` / `coach_perks_on` fixtures) until those steps replace it. A play or call has
one lead now, so "is on the play" means "leads it"; Decoy has no one left to help.

## Roster

Exactly eight player positions: QB, RB, WR, O-line, D-line, linebackers,
cornerbacks, safeties. Coach and special teams are separate from those slots.

* Each player type is a specialist (it has a perk) or its position's Basic type (no
  perk), marked by `FootballPlayerType.specialist`. That marker decides the Basic rules
  (the draft's weakest type, the AI's Basic weight) and which types a Rare Transfer can be.
* A lead's power multiplier is 1 + its coach's position modifier, capped at 1.30
  (`player_contribution_modifier`).
  Type IDs such as `qb_rb_mesh_reader` still name the old pairs; saves store them, so
  they stay.

## Drafting

* Each draft offer is three distinct player types drawn with equal odds from the
  position's seven (six specialists and Basic), in random order, for the human and the
  AI alike (`player_type_offer`).
* Every type has its own base stats. Each prospect rolls a seeded spread once (power
  ±2, volatility ±1 point, stamina ±3 points; `roll_prospect`) and keeps it when
  drafted. The card, the drafted player, and the Depth Chart all show those values.
* Basic is always the weakest overall, even against the worst specialist roll (checked
  at import, `_validate_catalog`).
* Save format 5 stores each mid-draft prospect's rolled stats. Drafted players keep
  whatever stats they were saved with.
* AI drafting: [ai.md](ai.md).

## Perks

* Specialist perks are active for both teams. Each is a typed kind with values in
  `football_player_catalog.py`. Wording (card line of 60 characters or fewer, full
  rules, callouts, preview notes) comes only from `src/ui/football_player_perks.py`.
* Perk history (snap index, uses, first downs) is rebuilt from match events by
  `football_perk_context.py`, never stored on the simulator. Uses spent on a
  challenged play are not refunded.
* Estimate perks live in `calculate_match_play_estimate`. Resolution uses it with the
  real call; previews and AI offense use the blind estimate ([plays.md](plays.md)).
* Resolution order: estimate inputs; roll; completion reroll; result swaps (offense
  first, at most one); the big-play roll (loss or breakaway); yards (big gain, run
  floor, defensive caps win); spot (offense, then the defense has the last word; each
  side at most once); clock; then cards.
* Perk draws have no hand ceiling.
* Every perk fires whenever its own trigger is met:

| Perk | Limit | Values |
|---|---|---|
| Checkdown | every | RB play after an incompletion +2 yards |
| Orbit Breakaway | 1/half | completed Short Pass: 25% chance of +8 yards |
| Outlet Repeat | 1/drive | Short Pass first down keeps the card |
| Downhill | every | Inside Run after an RB-led play +1 yard (+2 after a run) |
| Fall Forward | 1/drive | Inside Run under 1 yard gains 1 |
| Contested Catch | 1/game | failed Deep Pass rerolls the catch |
| Move the Sticks | 1/half | Short Pass 2 yards or less short moves the chains |
| Release Read | 1/drive | Deep Pass of 8+ yards: rival swaps a random call |
| Pass Pro | 1/game | first interception is incomplete instead |
| Tempo Read | 1/drive | Outside Run first down draws 1 |
| Four-Minute Drill | every | leading in the 2nd half: Inside Run +10 seconds |
| Pass Wall | 1/drive | completed Deep Pass: rival D-line −8 power for the drive |
| Deep Lock | every | the CB's Stop Deep Pass caps rival catches at 8 yards |
| Safety Blitz | every | 2nd/3rd-down pass vs the D-line's Stop Outside Run: +10% incompletion, +2 on a catch |

* Deep Lock and Safety Blitz depend on the owner's own defense call and stay in
  `scheme_keyed_defense` ([defense.md](defense.md)).
* Every fired perk is recorded as a `FootballPerkActivation` on its event.

Power perks (plan step 22C, 2026-12-12). Seven types kept their type and card IDs but
swapped a hard-to-read perk for a plain power bonus, with a new name and stats (save
format 12 renames old saves' players, [saves.md](saves.md)):

| Type ID | Type / Perk | When | Power |
|---|---|---|---|
| `qb_oline_silent_count` | Clutch Passer / Closer | QB play with 2:00 or less left in the 1st or 2nd half (not overtime) | QB +5 |
| `qb_wr_vertical_architect` | Slow Starter / Wakes Up Late | QB play | QB −3 in the 1st half, +5 in the 2nd half and overtime |
| `rb_qb_option_keeper` | Momentum Back / Momentum | RB-led play | RB +1 for each earlier first down or TD on an RB-led play this game, up to +5 |
| `wr_qb_route_technician` | Decoy Receiver / Decoy | WR-led play | the other player +5 (no one, since step 24A) |
| `dline_lb_a_gap_plug` | Sprint Rusher / Fresh Legs | DL-led call, DL at 3+ bars | DL +5 |
| `cb_s_trail_corner` | Captain Corner / Inspire | CB at 3+ bars | the lead of a call the CB does not lead +2 |
| `cb_dline_force_corner` | Coaching Corner / Sideline Help | call the CB does not lead | its lead +3 |

* They add to the other perk power bonuses in `estimate_perk_inputs` (applied in
  `football_matchup.py` before fatigue), for both teams. Conversions never trigger them.
* "2:00 or less" includes exactly 2:00. Momentum counts non-reversed snaps the RB led
  from the match events (`FootballPerkHistory.first_downs`), never a stored
  counter. Bars come from `match_energy` ([energy.md](energy.md)).
* Coaching Corner's base power is about 6 below the other CBs; Basic stays the weakest.
* Fresh Legs, Inspire, and Sideline Help depend on which defenders the call uses, so
  they are in `scheme_keyed_defense` and the blind estimate treats defenders as fully
  rested.
* Which callouts stay hidden: [defense.md](defense.md).

Growing perks (plan step 22G, 2026-12-13). Two more types kept their type IDs and
swapped their perk (save format 14 renames old saves' players, [saves.md](saves.md));
Mesh Read and Green Dog are gone:

| Type ID | Type / Perk | Tag | Rule |
|---|---|---|---|
| `qb_rb_mesh_reader` | Hot Hand QB / Hot Hand | +2 PER TD | QB +2 power for the rest of the game for each TD this game on a play the QB led; no cap |
| `lb_s_green_dog_blitzer` | Late Bloomer / Grows Each Week | +1 PER GAME | +1 power for good after every game the team plays; no cap |

* Hot Hand counts the team's non-reversed snaps this game that scored a touchdown led by
  the QB (`FootballPerkHistory.touchdowns`), rebuilt from
  the events, never saved; a two-point try or a TD on a play the QB did not lead adds
  nothing, and nothing carries to the next game. It adds to the QB's power in
  `estimate_perk_inputs` on QB plays only, for both teams; it reads only public facts,
  so the blind estimate and resolution agree, and it is not in `scheme_keyed_defense`.
  The perk tray chip and status show the bonus so far ("QB +4", "NOW +4"), like
  Momentum.
* Late Bloomer's base power is 6 below the other linebacker specialists' (still above
  Basic). `FootballShop.complete_match` (every game played: win or loss, regular season
  or playoffs; never a Bye Week) adds +1 to its run power and counts
  `FootballPlayer.games_played` (saved with the player; `player_growth` is the gain so
  far, already inside its power). A Transfer joins at 0. Every power on screen is the
  grown value; the Depth Chart card shows "GREW +N" and the card back and player popup
  say how much it has grown over how many games. A rival's Late Bloomer grows +1 for
  each pretend game its builder plays (week N's rival has grown N − 1).

## Transfers (save format 8)

In the shop:

* Rare (4 AP) and Very Rare (6 AP) TEAM cards, offered through the championship shop once
  their rarity unlocks: Rare from
  the shop before week 5, Very Rare from week 7 ([shop.md](shop.md)).
* Each position that can still take a Transfer is one item per rarity
  ([shop.md](shop.md#odds-plan-step-22h)); a Rare one then picks one of that position's six
  specialist types on the shop RNG. At most one Transfer
  offer per position is visible.
* Each offer rolls the draft spread around its base on the shop RNG and saves the roll
  (`transfer_offer_stats`). The base (`TRANSFER_BASE_STATS`) is the position's best
  drafted specialist by overall score, +10% Rare / +20% Very Rare in every stat
  (volatility down); checked at import.

Signing:

* It asks "Are you sure you want to replace your POSITION - PLAYER TYPE?" (YES/NO; NO,
  Esc, or a click outside spends nothing).
* It replaces that position's player for the rest of the run, drops every upgrade
  bought for the old player (permanent and pending), and makes the signed player that
  slot's starting player (`drafted_players`). The old player's Sponsor is lost too, and the
  question says so.
* One Transfer per position per run, read from the roster's `FootballPlayer.transfer`
  flag.
* Transfers wear the position's [picture](screens.md#player-pictures) with a visor and gold helmet stripe and rim
  (`player_art.transfer_gear`) and a TRANSFER ribbon. A bought card reads SIGNED, and
  its inspect panel describes only the player who joined.
* Rivals sign Transfers through their simulated shopping with the same rules.

Types: a Rare Transfer is a drafted specialist type with its normal perk. A
Very Rare one is the position's transfer-only type (never drafted) with one big-moment
perk:

| Position | Perk | Limit | Effect |
|---|---|---|---|
| QB | Short Memory | 1/game | a QB-play interception or lost fumble is erased |
| RB | Second Gear | 1/game | a clean run of 8+ yards breaks away |
| WR | Spectacular Grab | 1/game | a 3rd/4th-down WR incompletion, not goal-to-go, is caught for at least the line to gain |
| OL | Push the Pile | 1/half | on 3rd/4th and 4 or less, a short run or completed Short Pass is spotted at the line |
| DL | Wrecking Ball | 1/game | the rival's first 3rd/4th-down run is a tackle for loss |
| LB | Film Study | 1/game | the rival's first 3rd-down snap is a big stop whatever the call, spent even when it already was one |
| CB | House Call | 1/game | the first interception is returned for a touchdown |
| S | Angle Tackle | 1/half | a surviving rival breakaway is caught after 10 yards, at the 1 when closer |

* None depends on the defense call, so none is in `scheme_keyed_defense` and every
  callout shows. Two-point tries never trigger them.
* Resolution order: Film Study last in the counter step; Short Memory then Spectacular
  Grab after Pass Pro in the offense swaps; Wrecking Ball (wins) then Second Gear after
  the big-play roll; Angle Tackle after Contain and Deep Lock; Spectacular Grab's
  line-to-gain or Push the Pile as the offense's one spot change; House Call at the
  interception return.
