# Test suite speed-up (project plan step 12)

Measured on 2026-12-06 on the development Mac (4 performance + 4 efficiency
cores). macOS background services (media analysis, Spotlight, contacts sync)
kept the load average between about 4 and 14 the whole evening, so every
number below is from runs made back to back under the same conditions, and
quiet-machine times will be lower. "Before" is commit aa1bcf5 run from a
scratch copy; "after" is this change.

## Numbers

| | Before | After |
|---|---|---|
| Tests | 2,792 | 2,770 (22 deleted) |
| Full suite, one core | 3:02 (load 8-14); 3:44 in the step-12 brief | 1:30 (load about 5); 2:10 at load 11-14 |
| Full suite, parallel (8 workers) | 1:25 at load 2-8 (one 28-50 s test sets the floor); 3:06-3:15 at load 12-13 | 34.6 s at load 2-7 (31-34 s in three more runs at load 5-12); 1:21-2:10 at load 10-13 |
| Quick group (`-m "not slow"`), parallel | n/a | 17.9 s at load 7; 43-47 s at load 8-11 (2,663 tests) |
| Quick group, one core | n/a | 37 s at load 3 |
| Tests marked `slow` | n/a | 107 |

The full parallel suite passed three runs in a row (31.3 s, 33.2 s, 34.0 s),
plus `--shuffle=reverse`, `--shuffle=777`, and `--shuffle=4242` in parallel and
`--shuffle=777` on one core (quick group).

### 10 slowest tests, before (one core)

| Time | Test |
|---|---|
| 27.70 s | `test_run_save.py::test_version_2_save_at_the_old_playoffs_marker_migrates_into_the_playoffs` |
| 4.93 s | `test_run_save.py::test_round_trip_at_every_phase_and_decision` |
| 4.19 s | `test_transfers.py::test_rare_transfers_from_week_five_very_rare_from_week_seven_through_the_playoffs` |
| 3.23 s | `test_run_save.py::test_runs_with_perks_continue_identically_after_a_charge_and_mid_green_dog` |
| 3.00 s | `test_rarity_unlocks.py::test_rival_purchases_follow_the_schedule_and_rebuild_identically` |
| 2.68 s | `test_rarity_unlocks.py::test_remove_one_card_rate_is_the_same_before_and_after_rare_unlocks` |
| 2.58 s | `test_rarity_unlocks.py::test_coach_upgrades_are_uncommon_only_at_week_four_and_bye_week_from_week_seven` |
| 2.20 s | `test_transfers.py::test_offer_rate_matches_one_entry_per_position` |
| 2.10 s | `test_football_desktop.py::test_match_screen_text_fits_across_states_and_team_names` |
| 2.05 s | `test_run_save.py::test_save_is_well_under_fifty_milliseconds_late_in_a_match` |

### 10 slowest tests, after (one core)

| Time | Test |
|---|---|
| 2.12 s | `test_transfers.py::test_offer_rate_matches_one_entry_per_position` |
| 1.85 s | `test_ai_shopping.py::test_rivals_follow_every_shop_rule_and_never_buy_bye_week_or_challenge` |
| 1.83 s | `test_run_save.py::test_round_trip_at_every_phase_and_decision` |
| 1.61 s | `test_run_save.py::test_runs_continue_identically_after_bait_and_jump_or_keep_read_fired_this_half` |
| 1.41 s | `test_football_shop_screens.py::test_every_card_back_is_complete_with_many_upgrades` |
| 1.30 s | `test_run_save.py::test_runs_with_perks_continue_identically_after_a_charge_and_mid_green_dog` |
| 1.22 s | `test_ai_shopping.py::test_easy_rivals_never_remove_a_card` |
| 1.08 s | `test_football_desktop.py::test_match_screen_text_fits_across_states_and_team_names` |
| 1.08 s | `test_rarity_unlocks.py::test_coach_upgrades_are_uncommon_only_at_week_four_and_bye_week_from_week_seven` |
| 0.98 s | `test_playtest_log.py::test_the_file_holds_no_typed_names_paths_or_machine_details` |

## Commands

* Full suite (parallel, all cores): `SDL_VIDEODRIVER=dummy .venv/bin/python -m pytest`
* Quick group: `SDL_VIDEODRIVER=dummy .venv/bin/python -m pytest -m "not slow"`
* One file or one test (runs in-process, no worker start-up):
  `SDL_VIDEODRIVER=dummy .venv/bin/python -m pytest tests/test_four_plays.py`
* One core, for debugging: add `-n0` (`-p no:xdist` fails because the default
  options pass `-n`). Force workers for a single file with `-n 8`.
* Unmarked slow tests: `SDL_VIDEODRIVER=dummy .venv/bin/python -m pytest -n0 -m "not slow" --find-slow`
  (`--slow-threshold 0.3` is the default).
* Another order: `--shuffle=SEED` or `--shuffle=reverse`.

How it works: pytest-xdist (the only new dependency, in the `test` extra and
uv.lock) runs with `-n auto --dist loadgroup` from pyproject `addopts`.
`pytest_xdist_auto_num_workers` in `tests/conftest.py` sizes it: the whole
suite or a folder gets one worker per core, one file or single tests run
in-process (a worker costs about 2-3 s to start), and a few files get one
worker each. `loadgroup` keeps tests that share an expensive per-worker cache
on one worker (`@pytest.mark.xdist_group`). The `slow` marker is registered in
pyproject; the routine is in AGENTS.md "Development and Tests".

## Parallel safety

* The original suite already passed in parallel in file order. Every test already got its own app-data, home, and OS data folders from
  `tests/conftest.py`; no test uses a shared fixed path or a port, and a full
  run leaves no files in the project.
* Order dependence found with `--shuffle`: two tests
  (`test_transfers.py::test_the_ribbon_sits_in_the_tiles_bottom_half_clear_of_the_helmet`,
  `test_settings_screen.py::test_missing_artwork_falls_back_to_a_square`)
  failed whenever they ran after `test_desktop.py::test_window_loop_creates_profile_and_enters_run`
  (which calls `pygame.quit()`) and before anything initialized fonts again.
  This was already true before this change. The new autouse `fonts_ready`
  fixture starts every test with the font module initialized.
* Kit fonts are now cached for a whole worker and cleared only when pygame
  quits (`fresh_kit_fonts` wraps `pygame.quit` / `pygame.font.quit`, as
  `DesktopApplication.run` does), instead of after every test.
* Timing checks measure CPU time (`time.process_time`) so other workers can't
  make them fail: `test_save_is_well_under_fifty_milliseconds_late_in_a_match`
  (median of 10 saves under 50 ms) and
  `test_a_week_13_rival_builds_within_the_budget` (under 1 s).

## Game code changes (behavior-free)

* `src/ui/football_ui_kit.py`: `fit_wrapped` (the card-name fit every card face
  asks for every frame) remembers its answers in `_fit_wrapped`, an
  `lru_cache(4096)` keyed on the text, width, line limit, and the font objects
  themselves, so fonts reloaded after `plain_font.cache_clear()` never reuse an
  old answer. It was 73,000 calls and about 20 s of a profiled suite run; the
  UI files run about 26% faster, and the game draws card faces faster too.
* `src/ui/player_art.py`: `_tinted_player` multiplies each tint mask by its
  color in place (`mask.copy().fill(color, BLEND_RGBA_MULT)`) instead of
  filling a new surface and multiplying the mask onto it. Byte-for-byte the
  same sprite (checked on all 7 sprites with 56 color sets, black and white
  extremes included) and about 9x faster (13.3 ms -> 1.5 ms per sprite), which
  every draft screen and Depth Chart pays for each new uniform.

## Deleted tests (22)

Exact duplicates of a rule another test checks:

* `test_transfers.py::test_rare_transfers_from_week_five_very_rare_from_week_seven_through_the_playoffs`
  (8 s) - `test_rarity_unlocks.py::test_transfer_tiers_unlock_at_weeks_five_and_seven`
  now checks weeks 1-8, 11, and 13 and that every offered Transfer has rolled
  stats; `test_every_offer_and_reroll_shows_only_unlocked_rarities` checks
  Next Day rerolls (Transfers are Rare / Very Rare cards).
* `test_football_shop.py::test_player_catalog_offer_rarity_distribution` -
  `test_rarity_unlocks.py::test_player_upgrade_rarity_shares_keep_rarity_weights[7]`
  measures the same `RARITY_WEIGHTS` shares (12,000 draws), and
  `test_shop_offer_is_three_distinct_affordable_upgrades_and_seeded` checks
  distinct offers.

The same rule with an input that can't matter:

* `test_player_draft_redesign.py::test_draft_text_fits_for_team_colors_and_long_names[silver]`,
  `[crimson]`, `[purple]` - text fit is geometry; team colors only tint the
  art. `[navy]` (dark) and `[yellow]` (light) remain.
* `test_football_shop_screens.py::test_every_card_kind_fits_for_long_names_and_team_colors[Midnight-navy-silver]`
  and `[Test Owls-crimson-gold]` - short names can't overflow more than the
  longest name; the longest name and the light-color case remain.

Exact pixels of finished, checked-in art (the art processing was a one-time
job; the general checks remain):

* `test_player_art.py::test_football_remains_in_untinted_base` (3 cases) and
  `test_jersey_near_ball_is_tinted_without_recoloring_ball` (2 cases) -
  `test_packaged_layers_preserve_background_grass_and_isolate_tints` checks,
  for every sprite, that tints touch only mask pixels.
* `test_coach_draft_redesign.py::test_blitz_headset_boom_remains_opaque_without_green_spill` -
  `test_coach_portraits_have_clean_edges_and_connected_details` checks every
  portrait for green spill and stray pieces.
* `test_coach_draft_redesign.py::test_coach_green_key_preserves_dark_grass`
  (9 cases) - pinned the one-time portrait script's per-coach thresholds; the
  processed portraits are checked by the clean-edges test above.

Parts dropped inside kept tests:

* `test_football_desktop.py::test_match_screen_text_fits_across_states_and_team_names`
  plays one match with the long team name only (it also played one with
  "Test Owls").
* `test_football_shop.py::test_play_scheme_rarity_rolls_are_independent_and_offer_pools_are_respected`
  no longer measures the 58/24/12/6 shares over 1,000 shops (measured in
  `test_rarity_unlocks.py::test_plays_and_schemes_rarity_shares_keep_their_weights`);
  20 shops still check that only the given catalog is offered.

## Tests made cheaper

Run saves (`test_run_save.py`, 98 s -> about 25 s on one core):

* The deep run: the file's Easy rivals are made very weak (-20 power), so one
  seeded Easy run (seed 0) wins the title in about 1.5 s. It replaces scanning
  up to 120 seeded Easy runs for playoff states (the scan was cached per
  session, but the first test to use it paid about 35-50 s). Save-data
  snapshots of it (cached per worker; the tests that read them share one
  worker through `xdist_group("deep_run")`) feed the version 2 and version 3
  playoff migrations, the "playoffs without a
  bracket is unsupported" check, and the save-time check; the three "continue
  identically from the playoffs" tests replay the run to their point so the
  original stays a live controller that was never saved. Every migration test
  still runs its real `N -> N+1` step on a real save.
* `seeds_first` (`tests/football_run_driver.py`) tries the seeds that reached a
  goal when measured, then every other seed as before:
  `test_round_trip_at_every_phase_and_decision` (seeds 0, 1, 5, 11 first; 10 s
  -> 1.8 s), `test_runs_with_perks_continue_identically_after_a_charge_and_mid_green_dog`
  (0, 7), `test_runs_continue_identically_after_bait_and_jump_or_keep_read_fired_this_half`
  (0, 1).
* The 24 seeded `test_restored_run_continues_identically_to_the_original` runs
  are unchanged.

Rarity unlocks (`test_rarity_unlocks.py`, 33 s -> about 12 s):

* `test_every_offer_and_reroll_shows_only_unlocked_rarities`: weeks 1-7, 11,
  and 13 (weeks 8-10 and 12 unlock nothing new), 30 seeds instead of 60.
* `test_early_plays_and_schemes_slots_are_never_empty`: 100 seeds instead of 300.
* `test_remove_one_card_rate_is_the_same_before_and_after_rare_unlocks`: counts
  20,000 draws a week (the roll every Plays & Schemes slot makes) instead of
  building 2,500 shops a week; bounds 3.4-4.6%, over 4 standard deviations.
  The draw counts are cached and shared with the Plays & Schemes share test
  (`xdist_group("plays_draws")`).
* `test_coach_upgrades_are_uncommon_only_at_week_four_and_bye_week_from_week_seven`:
  50 seeds a week instead of 120.
* `test_rival_purchases_follow_the_schedule_and_rebuild_identically`: 3 seeds
  instead of 8 (every build buys all four rarities by week 13); rebuilds and
  the shorter-rebuild prefix are still real `build_rival` calls.

Shared week-13 rivals (`tests/rival_cache.py`): `build_rival` is deterministic
and frozen, so the tests that only read week-13 rivals share one build per key
on one worker (`xdist_group("week13_rivals")`):
`test_ai_shopping.py::test_rivals_follow_every_shop_rule_and_never_buy_bye_week_or_challenge`,
`test_easy_wastes_ap_and_hard_does_not`,
`test_energy_cards.py::test_rivals_buy_energy_cards_but_never_challenge`, and
the rarity rival test above. Determinism tests still call `build_rival`.

Direct setup instead of searching seeded runs:

* `test_run_save_desktop.py::test_continue_run_reopens_a_pending_removal_in_the_playbook`
  (4.8 s -> 0.14 s): the first shop is given Remove One Card and buys it
  through the real purchase path.
* `test_football_player_perks.py::test_controller_prompts_the_human_and_saves_mid_prompt`
  (3.5 s): tries seed 7 first.

Fewer or shorter runs:

* `test_early_kicks.py::test_ai_early_kicks_in_full_runs_are_only_late_third_down_field_goals`
  (5.8 s -> 0.9 s): 3 runs instead of 6, but now checks every match of each
  run (it only checked each run's last match).
* `test_football_ai_teams.py::test_playoff_fields_mix_rematches_and_new_teams`
  (2.9 s -> 1.0 s): 2 brackets instead of 4; each bracket's field is still
  checked, and rematches and new teams must both appear.
* `test_playtest_log.py`: `test_off_by_default_writes_nothing`,
  `test_write_errors_are_swallowed`, and `test_a_recorder_failure_stops_only_the_log`
  stop mid-match instead of at the second shop. The privacy, resume, and
  "gameplay identical with the log on or off" tests keep their full drives.

## Kept on purpose

Everything on the never-delete list stays: save format, migrations,
checksums, backups, damaged saves, newer-version refusal, restored runs
continuing identically, seed and stream determinism, privacy, the secret
defense call, and the core rules. The statistical sweeps whose bounds are
already about 4 standard deviations wide
(`test_offer_rate_matches_one_entry_per_position`, the rarity share tests,
the draft-offer odds) keep their counts and are marked `slow`. The legacy
auto-battler tests are untouched (step 17 decides about legacy code).
