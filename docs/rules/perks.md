# Players, drafting, perks, and Transfers

Code: `football_player_catalog.py`, `football_perk_context.py`,
`football_estimates.py`, `football_play_resolution.py`, `football_team_builder.py`.
Wording: `src/ui/football_player_perks.py`. Specs, with their recorded decisions:
[player-perks-proposal.md](../player-perks-proposal.md),
[transfers-proposal.md](../transfers-proposal.md).

## Roster

Exactly eight player positions: QB, RB, WR, O-line, D-line, linebackers,
cornerbacks, safeties. Coach and special teams are separate from those slots.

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
* Perk history (snap index, uses, charges) is rebuilt from match events by
  `football_perk_context.py`, never stored on the simulator. Uses spent on a
  challenged play are not refunded.
* Estimate perks live in `calculate_match_play_estimate`. Resolution uses it with the
  real call; previews and AI offense use the blind estimate ([plays.md](plays.md)).
* Resolution order: estimate inputs; roll; completion reroll; result swaps (offense
  first, at most one); the big-play roll (loss or breakaway); yards (big gain, run
  floor, defensive caps win); spot (offense, then the defense has the last word; each
  side at most once); clock; then cards.
* Perk draws have no hand ceiling.
* Every fired perk is recorded as a `FootballPerkActivation` on its event.
* Bait & Jump's payoff and Keep Read are each limited to once per half (each overtime
  round is its own half).
* Which callouts stay hidden: [defense.md](defense.md).

## Transfers (save format 8)

In the shop:

* Rare (4 AP) and Very Rare (6 AP) player-upgrade cards, offered through the
  championship shop at the normal `RARITY_WEIGHTS` once their rarity unlocks: Rare from
  the shop before week 5, Very Rare from week 7 ([shop.md](shop.md)).
* Inside a Rare or Very Rare roll, each position that can still take a Transfer is one
  entry beside the stat cards (`FootballShop._choose_entry`). A Rare entry then picks
  one of that position's six specialist types on the shop RNG. At most one Transfer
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
  slot's starting player (`drafted_players`).
* One Transfer per position per run, read from the roster's `FootballPlayer.transfer`
  flag.
* Transfers wear the position's sprite with a visor and gold helmet stripe and rim
  (`player_art.transfer_gear`) and a TRANSFER ribbon. A bought card reads SIGNED, and
  its inspect panel describes only the player who joined.
* Rivals sign Transfers through their simulated shopping with the same rules.

Types: a Rare Transfer is a drafted specialist type with its normal perk and partner. A
Very Rare one is the position's transfer-only type (never drafted) with one big-moment
perk:

| Position (partner) | Perk | Limit | Effect |
|---|---|---|---|
| QB (WR) | Short Memory | 1/game | a QB-play interception or lost fumble is erased |
| RB (OL) | Second Gear | 1/game | a clean Toss/Inside Run of 8+ yards breaks away |
| WR (RB) | Spectacular Grab | 1/game | a 3rd/4th-down WR incompletion, not goal-to-go, is caught for at least the line to gain |
| OL (QB) | Push the Pile | 1/half | on 3rd/4th and 4 or less, a short Option/Inside Run or completed Play-Action is spotted at the line |
| DL (LB) | Wrecking Ball | 1/game | the rival's first 3rd/4th-down run is a tackle for loss; Keep Read still protects |
| LB (CB) | Film Study | 1/game | the rival's first 3rd-down snap counts as stopped whatever the call, spent even when already stopped; Silent Count skips that snap |
| CB (S) | House Call | 1/game | the first interception is returned for a touchdown |
| S (LB) | Angle Tackle | 1/half | a surviving rival breakaway is caught after 10 yards, at the 1 when closer |

* None depends on the defense call, so none is in `scheme_keyed_defense` and every
  callout shows. Two-point tries never trigger them.
* Resolution order: Film Study last in the counter step; Short Memory then Spectacular
  Grab after Pass Pro in the offense swaps; Wrecking Ball (wins) then Second Gear after
  the big-play roll; Angle Tackle after Contain and Deep Lock; Spectacular Grab's
  line-to-gain or Push the Pile as the offense's one spot change; House Call at the
  interception return.
