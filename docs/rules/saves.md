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

## Playtest log

How to use it: [playtest-checklist.md](../playtest-checklist.md).

* The switch is `record_playtest_log` in `settings.json`; volumes and the switch share the
  file through `update_settings_file`, so neither drops the other's keys.
* One file per run, `<UTC date>_run-<run id>.jsonl` (`FootballGameController.run_id`, from
  the AI seed, not saved), appended line by line.
* Active time pauses for the pause menu, an unfocused or minimized window, and 120 s
  without input (`ActiveClock`); wall time is kept too.
* Any recorder error only stops the log.
