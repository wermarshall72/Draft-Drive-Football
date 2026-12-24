# Save format history and playtest-log details

The saving rules that apply to every change are in [AGENTS.md](../../AGENTS.md). Code:
`src/persistence/` (`migrations.py` holds `CURRENT_SCHEMA_VERSION` and the `N -> N+1`
steps).

## What each format added

| Format | Added |
|---|---|
| 2 | the match's `opening_possession`; per-event perk activations |
| 3 | the playoff bracket |
| 4 | the run's `ai_teams` draw (replacing `opponent_name`) and the bracket's catalog `team_ids` |
| 5 | each mid-draft prospect's rolled stats in the team builder's `current_offer` |
| 6 | a kick event's `kick_down` |
| 7 | the play-family rebalance: `_migrate_6_to_7` converts the 12 retired play ids in offensive decks, shop offers and purchases, and match events, keeping copy ids; adds the play result's optional `breakaway` |
| 8 | Transfers (rewrites nothing): a player may carry `transfer`, the shop `transfer_offer_stats` |
| 9 | AI shopping: the run's `rival_builder` |
| 10 | rival habits (rewrites nothing): a snap event may carry `defense_reset` |
| 11 | coin toss and college overtime: the simulator's `toss_rng`; a match saved in the old sudden-death overtime goes to a fresh round 1 with its toss pending |
| 12 | the seven plan step 22C power perks: `_migrate_11_to_12` drops the removed perk kinds from match-event activations and renames players still carrying an old type name (IDs unchanged) |
| 13 | plan step 22F's coach upgrades: `_migrate_12_to_13` drops Huddle Up (`huddle_up`) and Option Fit Clinic (`pattern_match`) from the shop's owned upgrades and purchases, empties an offer slot holding one, and drops them from both teams' upgrades in the live match and the Challenge snapshot |
| 14 | plan step 22G: a card copy may carry `upgrades` (`[copy id, card id, [upgrades]]`), a player `games_played`, and the shop's `pending_removal` may be a card upgrade. `_migrate_13_to_14` renames players still named Mesh Reader / Green-Dog Blitzer (Hot Hand QB / Late Bloomer), drops Mesh Read and Green Dog activations from match events (live match and Challenge snapshot), turns a pending Green Dog decision into the rival's next play (the load plays on to the human's next choice), and gives each Late Bloomer on the run's roster (and both teams of a live match) a games-played count equal to the games the run has played, keeping its saved power |
| 15 | plan step 22H's one card per play type: `_migrate_14_to_15` turns the 30 removed plays and 18 removed calls into their family's plain card wherever stored (both teams' decks, hands, and piles, shop offers and purchases, pending picks, match events, the active call, and the Challenge snapshot), keeping copy ids and their upgrades; special cards keep their ids. Result text already written in old events stays |
| 16 | plan step 22K's TEAM and PLAYBOOK shop: `_migrate_15_to_16` moves the offers and slots into the two sections (at least 4, at most 6; an offer that is gone becomes an empty slot), adds the shop's `sponsors`, `bye_week`, `team_offer_purchased`, and `paydays_offered` and the match's `team_a_coach_power` / `team_b_coach_power` (0 for a match in progress). Removed coaches are refunded at the price paid, except the four kicking ones, which become one Special Teams Coach with anything paid above 3 AP back; past 5 coaches the first 5 bought stay and the rest are refunded in full; the old next-shop AP bonus ends; Bye Week moves out of the coaches, pending or used |
| 17 | plan step 24A's four plays with one lead each: new play and call ids, 8-card starting decks, no setups. Older runs are **not converted** (below) |
| 18 | plan step 24B's player pictures: `_migrate_17_to_18` renames the saved picture of the D-line (`lineman` to `defensive_line`) and cornerbacks (`defensive_back` to `cornerback`); nothing else changes |
| 19 | plan step 25's perks: a player is `position`, stats, `perks` (stable perk ids), and `transfer`; the shop's `transfer_offers` holds each offered Transfer whole (replacing `transfer_offer_stats`); a match has `team_a_saved_ap` / `team_b_saved_ap`; an event's perk activation is `[perk, team, position, amount]` (no amount when 0). Older runs are **not converted** (below) |
| 20 | plan step 26's head coaches: new coach ids; the builder's `coach_offer` is `[[offense ids], [defense ids]]` instead of pairs; plays and events no longer hold `perk_effects`. Older runs are **not converted** (below) |
| 21 | plan step 28's 16 head coaches, three offered a side: `_migrate_20_to_21` leaves a hired staff alone and gives a run that hasn't hired yet a fresh offer from its seed (`coach_offer` null) |
| 22 | plan step 29's Big Play: a player's `big_play` replaces `volatility`, upgrade ids `*_volatility_*` become `*_big_play_*`, and a snap's play result may carry `wrecked`. `_migrate_21_to_22` gives each player 16% less their volatility (the average 10% becomes the average 6%, steadier players more), within 0-40%, everywhere players are stored |
| 23 | plan step 29's assistant coach slot: `_migrate_22_to_23` adds `coach_slot` false to every saved shop. A shop saved open keeps its offers, and the slot starts with the next ones |

## Runs from before format 20

A run whose head coaches gave power bonuses and had other rules can't be turned into a new one fairly
(nor one with the old player types, before format 19, or the six old plays, before 17), so
`OLDEST_PLAYABLE_VERSION` is 20 and there are no older migration steps.

* When the game finds one (in `run.json` or its backup), it moves the files aside whole, beside
  the save, as `run.old-rules-<stamp>.json` and `run.backup.old-rules-<stamp>.json`. Nothing is
  ever deleted or overwritten: if a file can't be moved, saving is refused.
* The menu says why once, in a short friendly message; the next start says nothing.
* The profile, record, and settings are separate files and are not touched.

## Playtest log

How to use it: [playtest-checklist.md](../playtest-checklist.md).

* The switch is `record_playtest_log` in `settings.json`; volumes and the switch share the
  file through `update_settings_file`, so neither drops the other's keys.
* One file per run, `<UTC date>_run-<run id>.jsonl` (`FootballGameController.run_id`, from
  the AI seed, not saved), appended line by line.
* Active time pauses for the pause menu, an unfocused or minimized window, and 120 s
  without input (`ActiveClock`); wall time is kept too.
* Any recorder error only stops the log.
* A shop segment lists card upgrades (`card_upgrades`: upgrade, card id, cost) beside
  removals; the decision counts add `start_card_upgrade`, `upgrade_card`, and
  `cancel_card_upgrade`.
* Plan step 22K adds three events beside the shop segment: `coach_sold` (card id, AP back),
  `payday` (card id, cost, AP paid), and `sponsor` (position, how many now).
* A shop segment's `ap_start` includes the AP carried in; `ap_saved` is what a finished
  shop passed on and `ap_wasted` what the week 13 shop left (0 in any other). Logs from
  before plan step 22I have no `ap_saved`: all their leftover AP was wasted. `next_day_ap`
  is the AP spent on Next Days at their real prices.
