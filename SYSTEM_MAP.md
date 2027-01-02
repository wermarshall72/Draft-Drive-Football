# System map

Where the code is: main files, entry points, and tests per feature. Rules live in
[docs/rules/](docs/rules/) (index in [AGENTS.md](AGENTS.md)); open work in
[FUTURE_WORK.md](FUTURE_WORK.md).

Folders: `src/engine/` (game rules, no pygame), `src/ui/` (pygame screens),
`src/persistence/` (all file I/O), `tests/`, `scripts/`.

## Godot (`godot/`, where the game is moving)

- **Rules:** [match.gd](godot/rules/match.gd) (state and decisions), [perks.gd](godot/rules/perks.gd) (the one table of items), [play_rules.gd](godot/rules/play_rules.gd),
  [teams.gd](godot/rules/teams.gd), [rival_ai.gd](godot/rules/rival_ai.gd), [dice.gd](godot/rules/dice.gd). Tests: [test_items.gd](godot/tests/test_items.gd),
  [test_rules.gd](godot/tests/test_rules.gd), [test_special_cards.gd](godot/tests/test_special_cards.gd) (Challenge), [random_matches.gd](godot/tests/random_matches.gd), [compare_python.gd](godot/tests/compare_python.gd), [first_hand.gd](godot/tests/first_hand.gd) (secrecy).
- **The run:** [season.gd](godot/rules/season.gd) (draft, season, playoffs), [shop.gd](godot/rules/shop.gd), [shop_items.gd](godot/rules/shop_items.gd) (prices and
  chances), [rivals.gd](godot/rules/rivals.gd), [saved_run.gd](godot/saving/saved_run.gd) (the save file). Tests: [test_season.gd](godot/tests/test_season.gd),
  [test_saving.gd](godot/tests/test_saving.gd), [random_seasons.gd](godot/tests/random_seasons.gd); old saves: `godot/tests/old_saves/`. Simulated players: [good_player.gd](godot/tests/good_player.gd),
  [new_player.gd](godot/tests/new_player.gd), run by [season_player.gd](godot/tests/season_player.gd).
- **Screens:** [game.gd](godot/game.gd) (entry point, `game.tscn`), [match_screen.gd](godot/match_screen.gd), [parts.gd](godot/parts/parts.gd), cards and piles in [card_parts.gd](godot/parts/card_parts.gd).
  Tests: [test_screen.gd](godot/tests/test_screen.gd), [play_window.gd](godot/tests/play_window.gd).
  Testing only: [match_main.gd](godot/match_main.gd) (`match.tscn`), [try_out.gd](godot/try_out.gd).
- **The run's screens:** `godot/screens/` (shared: [page.gd](godot/screens/page.gd); pause, settings, and questions: [boxes.gd](godot/screens/boxes.gd); one file for each other screen), parts in
  [screen_parts.gd](godot/parts/screen_parts.gd). Tests: [play_run.gd](godot/tests/play_run.gd), [test_stats.gd](godot/tests/test_stats.gd), [test_shop_screen.gd](godot/tests/test_shop_screen.gd), [smooth.gd](godot/tests/smooth.gd).
  Pictures: [screen_pictures.gd](godot/tests/screen_pictures.gd).
- **Files:** [saved_run.gd](godot/saving/saved_run.gd), [profile.gd](godot/saving/profile.gd) (team and settings), [safe_file.gd](godot/saving/safe_file.gd), [playtest_log.gd](godot/saving/playtest_log.gd).
- **Scripts:** `godot/make/` ([check_rules.sh](godot/make/check_rules.sh), [pictures.sh](godot/make/pictures.sh), [step_pictures.sh](godot/make/step_pictures.sh), [screen_pictures.sh](godot/make/screen_pictures.sh),
  [play_runs.sh](godot/make/play_runs.sh),
  [make_badges.py](godot/make/make_badges.py),
  [measure.sh](godot/make/measure.sh), [first_hand.sh](godot/make/first_hand.sh), [season.sh](godot/make/season.sh), [seasons.sh](godot/make/seasons.sh); how strong rivals are: `LEVELS` in rivals.gd).

## Shell and menus

- **Launch and run loop:** [desktop.py](src/desktop.py) (`python -m src.desktop`, `--data-dir`,
  `--profile-path`; [play.command](play.command) starts it with uv), [application.py](src/ui/application.py) (`DesktopApplication.run`,
  saving, starting and continuing runs, transitions), [navigation.py](src/ui/navigation.py) (`ScreenManager`).
  Tests: [test_desktop.py](tests/test_desktop.py).
- **Redraw:** [frame_clock.py](src/ui/frame_clock.py) (`keep_drawing`, `wake_at`, `begin_motion`), [font_cache.py](src/ui/font_cache.py) (`CachedFont`), [scaling.py](src/ui/scaling.py) (`SharpScaler`: window scaling on several cores, or of one area),
  `FootballMatchScreen._request_frames`. Tests: [test_idle_frames.py](tests/test_idle_frames.py),
  [test_present.py](tests/test_present.py).
- **Making pictures:** [surfaces.py](src/ui/surfaces.py) (`opaque_surface`, `shrink`, `blit_shrunk`). Tests:
  [test_solid_pictures.py](tests/test_solid_pictures.py) (macOS's format, clean edges, no plain surfaces).
- **Movement:** [motion.py](src/ui/motion.py) (`MotionClock`, `TitleFlip`, `CardMotion`), [football_shop_sign.py](src/ui/football_shop_sign.py)
  (SHOP sign, `BallFlight`), [football_shop_opening.py](src/ui/football_shop_opening.py) (`ShopOpening`). Tests:
  [test_movement.py](tests/test_movement.py).
- **Retro kit:** [pixel.py](src/ui/pixel.py) (shapes, icons, `button_face`, `turf_field`), [pixel_font.py](src/ui/pixel_font.py) (5x7 and narrow
  fonts), [team_colors.py](src/ui/team_colors.py) (`uniform_colors`, `use_team_color`), [run_tracker.py](src/ui/run_tracker.py). Tests:
  [test_pixel_style.py](tests/test_pixel_style.py), [test_run_tracker.py](tests/test_run_tracker.py), [test_present.py](tests/test_present.py) (scaling).
- **Styles and shared widgets:** [style.py](src/ui/style.py), [theme.py](src/ui/theme.py) (team colors), [football_ui_kit.py](src/ui/football_ui_kit.py)
  (fonts, `text_audit`, panels, buttons), [widgets.py](src/ui/widgets.py), [screens.py](src/ui/screens.py), [layout.py](src/ui/layout.py), [text.py](src/ui/text.py),
  [coach_fonts.py](src/ui/coach_fonts.py), [stat_icons.py](src/ui/stat_icons.py) (`StatIconFont`),
  [stat_text.py](src/ui/stat_text.py) (`format_power`, `big_play_sentence`). Tests: [test_stat_icons.py](tests/test_stat_icons.py),
  [test_coach_fonts.py](tests/test_coach_fonts.py), [test_playtest_quick_fixes.py](tests/test_playtest_quick_fixes.py), [test_quick_polish.py](tests/test_quick_polish.py).
- **Main menu:** [main_menu.py](src/ui/main_menu.py), [main_menu_art.py](src/ui/main_menu_art.py) (`draw_menu_field`, `draw_menu_motion`), [football_run_summary.py](src/ui/football_run_summary.py). Tests:
  [test_main_menu.py](tests/test_main_menu.py), [test_menu_scene.py](tests/test_menu_scene.py).
- **Settings and profile:** [profile_screen.py](src/ui/profile_screen.py), [team_helmet.py](src/ui/team_helmet.py), [volume_slider.py](src/ui/volume_slider.py),
  [profile.py](src/profile.py) (`ProfileController`), [audio_settings.py](src/audio_settings.py). Tests: [test_settings_screen.py](tests/test_settings_screen.py),
  [test_profile.py](tests/test_profile.py).
- **Pause menu:** [football_pause_menu.py](src/ui/football_pause_menu.py) (`PauseMenu`). Tests: [test_pause_menu.py](tests/test_pause_menu.py).
- **Collection:** [collection_view.py](src/ui/collection_view.py) (`CollectionView`: input, layout, details panel; `CollectionScreen` from the main menu; the pause menu
  opens the view itself), [collection_items.py](src/ui/collection_items.py) (`tab_items` from the catalogs, `tab_pages`, `owned_marks`),
  [collection_pictures.py](src/ui/collection_pictures.py) (`CollectionArt`). Tests: [test_collection_items.py](tests/test_collection_items.py),
  [test_collection_screen.py](tests/test_collection_screen.py).
- **How to Play and tips:** [how_to_play.py](src/ui/how_to_play.py) (two pages: `SECTIONS`, `MATCHES`, then `TRIGGER_GROUPS`, `WORD_SECTIONS`), [football_tips.py](src/ui/football_tips.py) (`TipState`,
  `TIP_TEXT`). Tests: [test_first_time_help.py](tests/test_first_time_help.py).

## Run

- **Run screen:** [football_run_screen.py](src/ui/football_run_screen.py) (phases, buttons, `_submit`, `begin` / `restore`
  / `resume`), [football_run_match.py](src/ui/football_run_match.py) (`RunMatchMixin`: match input, `MATCH_TIPS`). Tests:
  [test_football_desktop.py](tests/test_football_desktop.py) (the headless flow), [test_football_ui_interactions.py](tests/test_football_ui_interactions.py).
- **Controller:** [football_controller.py](src/engine/football_controller.py) (`FootballGameController`), [football_run_state.py](src/engine/football_run_state.py)
  (state views), [football_controller_save.py](src/engine/football_controller_save.py). Tests: [test_football_controller.py](tests/test_football_controller.py).
- **Coach and player draft:** [football_team_builder.py](src/engine/football_team_builder.py), [football_coaches.py](src/engine/football_coaches.py),
  [football_player_catalog.py](src/engine/football_player_catalog.py) (`roll_prospect`), [football_appearance.py](src/engine/football_appearance.py); screens
  [football_coach_view.py](src/ui/football_coach_view.py), [football_player_draft_view.py](src/ui/football_player_draft_view.py), [football_draft_interaction.py](src/ui/football_draft_interaction.py),
  [football_head_coaches.py](src/ui/football_head_coaches.py) (coach names and lines), [coach_art.py](src/ui/coach_art.py), [player_art.py](src/ui/player_art.py) (player pictures in team colors), [perk_heads.py](src/ui/perk_heads.py) (the 20 heads' skin tones), pictures in `src/ui/assets/players/`,
  [football_display.py](src/ui/football_display.py). Tests: [test_football_team_builder.py](tests/test_football_team_builder.py), [test_football_coaches.py](tests/test_football_coaches.py),
  [test_draft_prospects.py](tests/test_draft_prospects.py), [test_coach_draft_redesign.py](tests/test_coach_draft_redesign.py), [test_coach_selection_screen.py](tests/test_coach_selection_screen.py),
  [test_player_draft_redesign.py](tests/test_player_draft_redesign.py), [test_football_player_catalog.py](tests/test_football_player_catalog.py), [test_player_art.py](tests/test_player_art.py),
  [test_perk_heads_on_screens.py](tests/test_perk_heads_on_screens.py) (heads and helmets on every screen).
- **Playoffs and champion:** [football_playoffs.py](src/engine/football_playoffs.py) (`game_label`), [football_playoff_bracket.py](src/ui/football_playoff_bracket.py),
  [football_champion.py](src/ui/football_champion.py) (`FootballChampionView`). Tests: [test_football_playoffs.py](tests/test_football_playoffs.py),
  [test_football_playoff_bracket_view.py](tests/test_football_playoff_bracket_view.py), [test_champion_screen.py](tests/test_champion_screen.py).
- **Rival teams:** [football_ai_teams.py](src/engine/football_ai_teams.py) (catalog, `draw_run_ai_teams`),
  [football_ai_team_colors.py](src/ui/football_ai_team_colors.py) (`opponent_colors`). Tests: [test_football_ai_teams.py](tests/test_football_ai_teams.py),
  [test_football_ai_team_colors.py](tests/test_football_ai_team_colors.py).
- **Results:** [football_result.py](src/ui/football_result.py), [football_result_stats.py](src/ui/football_result_stats.py). Tests:
  [test_football_result_screen.py](tests/test_football_result_screen.py), [test_football_result_stats.py](tests/test_football_result_stats.py).

## Shop

- **Engine:** [football_shop.py](src/engine/football_shop.py) (`FootballShop`), [football_shop_models.py](src/engine/football_shop_models.py) (data types,
  `RARITY_UNLOCK_WEEKS`, `SHOP_ITEM_WEIGHTS`, `apply_player_upgrade`), [football_shop_catalog.py](src/engine/football_shop_catalog.py) (catalogs),
  [football_shop_offers.py](src/engine/football_shop_offers.py) (`ShopOffersMixin`, `_draw_card`, the assistant coach slot `_draw_coach`). Tests: [test_football_shop.py](tests/test_football_shop.py), [test_coach_slot.py](tests/test_coach_slot.py),
  [test_team_shop_22k.py](tests/test_team_shop_22k.py) (new coaches, selling, Sponsors, Payday, Bye Week, rivals),
  [test_rarity_unlocks.py](tests/test_rarity_unlocks.py), [test_shop_odds.py](tests/test_shop_odds.py),
  [test_saving_ap.py](tests/test_saving_ap.py) (saved AP and Next Day prices: engine, rivals, screen, saves, log).
- **Landing screen:** [football_shop_view.py](src/ui/football_shop_view.py), [football_shop_card_paint.py](src/ui/football_shop_card_paint.py) (offer cards),
  [football_shop_header.py](src/ui/football_shop_header.py) (season, rival, AP box; sign and opening: see Movement),
  [football_shop_roster.py](src/ui/football_shop_roster.py) (YOUR PLAYERS, YOUR COACHES, SELL), [football_player_popup.py](src/ui/football_player_popup.py),
  [football_shop_unlock.py](src/ui/football_shop_unlock.py) (unlock popup), [upgrade_symbols.py](src/ui/upgrade_symbols.py) (NEXT GAME and WHOLE RUN), [football_inspect.py](src/ui/football_inspect.py) (`InspectState`, inspect
  panels). Tests: [test_football_shop_screens.py](tests/test_football_shop_screens.py), [test_team_shop_screen.py](tests/test_team_shop_screen.py),
  [test_shop_player_strip.py](tests/test_shop_player_strip.py),
  [test_shop_reskin.py](tests/test_shop_reskin.py) (tip spot, whistle, gray prices, raised card).
- **Depth Chart and Playbook:** [football_review_view.py](src/ui/football_review_view.py), [football_depth_chart.py](src/ui/football_depth_chart.py),
  [football_shop_review.py](src/ui/football_shop_review.py) (filters, flips, scrolling), [football_player_upgrade_details.py](src/ui/football_player_upgrade_details.py).
  Tests: [test_football_playbook_view.py](tests/test_football_playbook_view.py), [test_football_shop_screens.py](tests/test_football_shop_screens.py).
- **Effect lines:** every item's one line, and the triggers, in [football_effect_lines.py](src/engine/football_effect_lines.py) (`coach_line`, `head_coach_line`, `perk_line`, `CARD_LINES`, `TRIGGERS`);
  whether it counts now in [football_effect_live.py](src/engine/football_effect_live.py), gathered for a match card by [football_live_lines.py](src/ui/football_live_lines.py); the gold and gray tags in
  [effect_tags.py](src/ui/effect_tags.py). Tests: [test_effect_lines.py](tests/test_effect_lines.py) (words, numbers, tags against real plays, secrecy; helpers [effect_words.py](tests/effect_words.py)).
- **Coaches:** math in [football_rules.py](src/engine/football_rules.py), the situational and strategy ones (`strategy_yards`, `snap_changes`, `SECRET_COACH_KINDS`) in
  [football_coach_effects.py](src/engine/football_coach_effects.py), catalog in [football_shop_catalog.py](src/engine/football_shop_catalog.py),
  where each shows and its live values in [football_coach_upgrade_details.py](src/ui/football_coach_upgrade_details.py), pictures in [coach_upgrade_art.py](src/ui/coach_upgrade_art.py). Tests: [test_football_coach_upgrades.py](tests/test_football_coach_upgrades.py),
  [test_coach_upgrades_22f.py](tests/test_coach_upgrades_22f.py), step 29's coaches and versions in
  [test_shop_builds.py](tests/test_shop_builds.py) (engine, whole seasons) and [test_shop_builds_ui.py](tests/test_shop_builds_ui.py).
- **Transfers:** [football_player_catalog.py](src/engine/football_player_catalog.py) (`roll_transfer`,
  `TRANSFER_BASE_STATS`), [football_shop_catalog.py](src/engine/football_shop_catalog.py) (`TRANSFER_CATALOG`), `_sign_transfer`,
  [football_transfer_view.py](src/ui/football_transfer_view.py), `player_art.worn_by`. Tests: [test_transfers.py](tests/test_transfers.py).

## Match engine

- **Models:** [football_enums.py](src/engine/football_enums.py) (enums, families), [football.py](src/engine/football.py) (cards, events, match
  state), [football_roster.py](src/engine/football_roster.py), [football_match_save.py](src/engine/football_match_save.py). Tests: [test_football_models.py](tests/test_football_models.py).
- **Simulator core:** [football_simulator.py](src/engine/football_simulator.py) (`FootballMatchSimulator`: calls,
  period boundaries; mixins below). Tests: [test_football_simulator.py](tests/test_football_simulator.py).
- **Snaps:** [football_play_resolution.py](src/engine/football_play_resolution.py) (`resolve_offensive_play`), [football_rules.py](src/engine/football_rules.py)
  (`FAMILY_PROFILES`, Big Play's constants), [football_snap_roll.py](src/engine/football_snap_roll.py) (`roll_snap`, `wrecked`). Tests: [test_big_play.py](tests/test_big_play.py) (the stat, the draft's trade), [test_four_plays.py](tests/test_four_plays.py)
  (the plays, leads, three results, WHY line).
- **Head coaches:** [football_coaches.py](src/engine/football_coaches.py) (catalog), [football_head_coaches.py](src/engine/football_head_coaches.py) (their rules, `add_head_coaches`), [football_rival_coaches.py](src/ui/football_rival_coaches.py) (the rival's, in the shop and match). Tests: [test_football_coaches.py](tests/test_football_coaches.py), [test_football_new_coaches.py](tests/test_football_new_coaches.py) (step 28's 12, whole seasons), [test_secret_pictures.py](tests/test_secret_pictures.py).
- **Paused:** [football_pauses.py](src/engine/football_pauses.py) (Small Playbook). Tests: [test_pauses.py](tests/test_pauses.py).
- **Estimates:** [football_estimates.py](src/engine/football_estimates.py) (`calculate_match_play_estimate`,
  `calculate_blind_play_estimate`), [football_matchup.py](src/engine/football_matchup.py)
  (`calculate_matchup_power`). Tests: [test_secret_defense.py](tests/test_secret_defense.py).
- **Special cards:** [football_card_effects.py](src/engine/football_card_effects.py) (`FootballCardEffect` effects: `snap_situation` with 22E's counts, `play_reading`, `scheme_reading`, `play_clock_seconds`); Tires' drain in [football_fatigue.py](src/engine/football_fatigue.py); which effect applies now, counts, and `card_title` in [football_card_tags.py](src/ui/football_card_tags.py). Tests: [test_card_effects.py](tests/test_card_effects.py) (22D), [test_card_effects_medium.py](tests/test_card_effects_medium.py) (22E), [test_shop_builds.py](tests/test_shop_builds.py) (29).
- **Rival habits:** [football_habits.py](src/engine/football_habits.py), `FootballAI.call_likes`, `choose_defense_reset`.
  Tests: [test_rival_habits.py](tests/test_rival_habits.py).
- **Energy:** [football_fatigue.py](src/engine/football_fatigue.py) (`match_energy`, `power_kept`), [football_match_energy.py](src/ui/football_match_energy.py)
  (tooltip, Depth Chart row). Tests: [test_tired_players.py](tests/test_tired_players.py), [test_energy_cards.py](tests/test_energy_cards.py).
- **Cards and hands:** [football_decks.py](src/engine/football_decks.py) (catalogs, starter decks), [football_hands.py](src/engine/football_hands.py)
  (`HandsMixin`). Tests: [test_football_decks.py](tests/test_football_decks.py), [test_football_play_catalog.py](tests/test_football_play_catalog.py).
- **Card upgrades:** [football_card_upgrades.py](src/engine/football_card_upgrades.py) (Power / No-Tire on one copy,
  `best_copy`, `active_call_copy`); bought via `FootballShop.upgrade_owned_card`. Tests: [test_plan_22g.py](tests/test_plan_22g.py).
- **Bonus cards and Challenge:** [football_bonus_cards.py](src/engine/football_bonus_cards.py) (`BonusCardsMixin`,
  `resolve_bonus_card`), `used_bonus_copies`. Tests: [test_football_bonus_cards.py](tests/test_football_bonus_cards.py),
  [test_bonus_card_half_limit.py](tests/test_bonus_card_half_limit.py), [test_bonus_only_hand.py](tests/test_bonus_only_hand.py), [test_kick_challenge.py](tests/test_kick_challenge.py).
- **Kicks and tries:** [football_kicking.py](src/engine/football_kicking.py) (`KickingMixin`, `_resolve_kick`, odds),
  [football_conversions.py](src/engine/football_conversions.py) (`ConversionsMixin`). Tests: [test_early_kicks.py](tests/test_early_kicks.py),
  [test_ai_kicking.py](tests/test_ai_kicking.py).
- **Clock, periods, toss, overtime:** [football_clock.py](src/engine/football_clock.py) (`run_clock`),
  [football_match_flow.py](src/engine/football_match_flow.py) (`_advance_period_if_expired`, `_overtime_after_drive`,
  `_record_event`). Tests: [test_two_minute_warning.py](tests/test_two_minute_warning.py), [test_coin_toss_overtime.py](tests/test_coin_toss_overtime.py)
  (helpers [overtime_helpers.py](tests/overtime_helpers.py)).
- **Player perks:** the 20 perks, their values, and draft and Transfer rolls (`stat_split`, `StatTrade`) in [football_player_catalog.py](src/engine/football_player_catalog.py);
  when each works in [football_perk_context.py](src/engine/football_perk_context.py) (`lead_perks`, `offense_perk_effects`, `defense_perk_effects`, `perk_history`,
  `scheme_keyed_defense`); [football_player_perks.py](src/ui/football_player_perks.py) (names and lines), [football_match_perks.py](src/ui/football_match_perks.py)
  (tray, popup), gold titles in `football_card_faces` with their wave `motion.TitleWaves`. Secrecy tests: [test_secret_defense.py](tests/test_secret_defense.py),
  [test_secret_pictures.py](tests/test_secret_pictures.py). Tests: [test_football_player_perks.py](tests/test_football_player_perks.py), [test_football_player_perk_text.py](tests/test_football_player_perk_text.py),
  [test_football_perk_ui.py](tests/test_football_perk_ui.py) (helpers [perk_helpers.py](tests/perk_helpers.py)).

## AI

- **Choices:** [football_ai.py](src/engine/football_ai.py) (`FootballAI.choose_action`), [football_ai_offense.py](src/engine/football_ai_offense.py),
  [football_ai_defense.py](src/engine/football_ai_defense.py), [football_ai_kicking.py](src/engine/football_ai_kicking.py), [football_ai_settings.py](src/engine/football_ai_settings.py) (difficulty,
  tuning). Tests: [test_football_ai.py](tests/test_football_ai.py).
- **Rivals:** [football_ai_draft.py](src/engine/football_ai_draft.py) (`draft_roster`), [football_ai_shop.py](src/engine/football_ai_shop.py) (`build_rival`,
  `FootballAIShopPolicy`). Tests: [test_ai_shopping.py](tests/test_ai_shopping.py) (cached builds [rival_cache.py](tests/rival_cache.py)).
- **Rival plans:** [football_rival_plans.py](src/engine/football_rival_plans.py) (the table), [football_ai_plan_values.py](src/engine/football_ai_plan_values.py)
  (`PlannedTeamValues`, what offers are worth to a plan), [measure_rival_plans.py](scripts/measure_rival_plans.py) (builds, `--games`, `--time`).
  Tests: [test_rival_plans.py](tests/test_rival_plans.py). Tables: [rival-plans.md](docs/rival-plans.md).

## Match screen

- **Screen:** [football_match_screen.py](src/ui/football_match_screen.py) (`FootballMatchScreen`), [football_match_layout.py](src/ui/football_match_layout.py)
  (rectangles, `MatchActions`), [football_match_overlays.py](src/ui/football_match_overlays.py) (popups, tooltips),
  [football_match_interaction.py](src/ui/football_match_interaction.py) (drag, scroll). Tests: [test_football_desktop.py](tests/test_football_desktop.py).
- **Text and play lines from events:** [football_match_events.py](src/ui/football_match_events.py) (`outcome`, `why_line`,
  `clock_note`), [football_match_lines.py](src/ui/football_match_lines.py), [football_match_replay.py](src/ui/football_match_replay.py) (period labels,
  `rival_drive_end`). Tests: [test_football_match_presentation.py](tests/test_football_match_presentation.py).
- **Replays and drive box:** [football_match_playback.py](src/ui/football_match_playback.py) (`MatchPlayback`),
  [football_match_drive.py](src/ui/football_match_drive.py) (PAUSE and SKIP on the field too). Tests: [test_rival_drive_end.py](tests/test_rival_drive_end.py).
- **Match popups:** [football_match_plate.py](src/ui/football_match_plate.py) (result plate, TOUCHDOWN! banner, their perk line),
  [football_match_badges.py](src/ui/football_match_badges.py) (perk badges); pausing a replay is in `FootballMatchScreen`.
  A replayed play's length is `play_ms` in `football_match_playback`, a replay's label `replay_label` in
  `football_match_replay`, and the perks' order (`shown_perks`) and the plate's pick (`main_perk`) in `football_match_events`.
  Tests: [test_match_popups.py](tests/test_match_popups.py), [test_rival_drive_popups.py](tests/test_rival_drive_popups.py), [test_outcome_strip_text.py](tests/test_outcome_strip_text.py) (text fit).
- **Panels:** [football_match_scoreboard.py](src/ui/football_match_scoreboard.py), [football_match_field.py](src/ui/football_match_field.py),
  [football_match_outcome.py](src/ui/football_match_outcome.py) (the box under the field), [football_match_hand.py](src/ui/football_match_hand.py),
  [football_match_piles.py](src/ui/football_match_piles.py), [football_match_popups.py](src/ui/football_match_popups.py), [football_match_kick.py](src/ui/football_match_kick.py).
- **Coin toss and 2:00 popups:** [football_match_alerts.py](src/ui/football_match_alerts.py), [football_coin_toss.py](src/ui/football_coin_toss.py),
  [football_two_minute.py](src/ui/football_two_minute.py). Tests: [test_coin_toss_popup.py](tests/test_coin_toss_popup.py), [test_two_minute_warning.py](tests/test_two_minute_warning.py).
- **Card faces:** [football_card_faces.py](src/ui/football_card_faces.py) (`draw_card_face`), shared by the hand, shop, and
  Playbook; [football_card_art.py](src/ui/football_card_art.py) (bonus pictures),
  [football_lead_scene.py](src/ui/football_lead_scene.py) (the lead and symbol: `place_scene`, `lead_scene`; `team_looks`, `rival_looks`),
  [play_symbols.py](src/ui/play_symbols.py) (the four symbols and shields, `matchup`, a defense's boxes, `draw_versus`),
  [football_card_variants.py](src/ui/football_card_variants.py) (symbols, ring, count),
  [football_card_boxes.py](src/ui/football_card_boxes.py) (hover boxes). Tests:
  [test_play_symbols.py](tests/test_play_symbols.py) (symbols, boxes against the engine, secrecy, upgrade symbols), [test_lead_cards.py](tests/test_lead_cards.py) (all 32 cards at every size, tired leads), [test_new_look.py](tests/test_new_look.py) (22J: roles, team colors, art, variants, boxes, secrets), [test_whole_text.py](tests/test_whole_text.py), [test_match_reskin.py](tests/test_match_reskin.py) (end zones, defense title size,
  the pixel coin).

## Practice match

One unsaved match on the simpler rules ([practice-match.md](docs/rules/practice-match.md)); nothing here is shared with a run.

- **Rules:** [practice_rules.py](src/engine/practice_rules.py) (numbers, special cards, the green box, matrices, `read_card`), [practice_match.py](src/engine/practice_match.py)
  (`PracticeMatch`, its `Event`s), [practice_teams.py](src/engine/practice_teams.py) (three teams, the rival and its labels),
  [practice_ai.py](src/engine/practice_ai.py). Tests: [test_practice_match.py](tests/test_practice_match.py). Balance: [measure_practice_match.py](scripts/measure_practice_match.py).
- **Screens:** [practice_screen.py](src/ui/practice_screen.py) (flow, hand, buttons), [practice_panels.py](src/ui/practice_panels.py) (setup, picture page,
  playbook, scheme popup, result box), [practice_card.py](src/ui/practice_card.py) (card face, patterns, range bar, matrix), [practice_field.py](src/ui/practice_field.py) (top bar, field,
  result words). Tests: [test_practice_screen.py](tests/test_practice_screen.py). Picture page seen: [practice_settings.py](src/practice_settings.py).

## Saving and tools

- **Saves:** [run_save.py](src/persistence/run_save.py) (`RunSaveStore`), [migrations.py](src/persistence/migrations.py) (`CURRENT_SCHEMA_VERSION`),
  [paths.py](src/persistence/paths.py), [atomic_io.py](src/persistence/atomic_io.py), [save_data.py](src/engine/save_data.py) (`UnsupportedSave`). Tests: [test_run_save.py](tests/test_run_save.py),
  [test_run_save_desktop.py](tests/test_run_save_desktop.py), [test_persistence_paths.py](tests/test_persistence_paths.py);
  real old runs in `tests/fixtures/`.
- **Playtest log:** [playtest_log.py](src/persistence/playtest_log.py), [playtest_recorder.py](src/playtest_recorder.py), [playtest_settings.py](src/playtest_settings.py),
  [football_match_stats.py](src/engine/football_match_stats.py), [summarize_playtest_log.py](scripts/summarize_playtest_log.py). Tests: [test_playtest_log.py](tests/test_playtest_log.py).
- **Balance:** [measure_football_balance.py](scripts/measure_football_balance.py): `--season` plays whole seasons (`--runs`,
  `--workers`, `--proxy standard|greedy|mixer|learner`, `--rivals shopping|legacy`); `--perks`,
  `--transfers`, `--skip-plays` shape single-game samples. [measure_player_perks.py](scripts/measure_player_perks.py): each perk's win rate on one player. [measure_big_play.py](scripts/measure_big_play.py): each stat's worth, draft styles, a star, RED ZONE. [measure_head_coaches.py](scripts/measure_head_coaches.py): each head coach's (`--builds`: with decks that suit it; `+` played on purpose, `~` at random). [measure_shop_builds.py](scripts/measure_shop_builds.py): step 29's coaches, versions, and each head coach's strongest builds. [measure_shop_sightings.py](scripts/measure_shop_sightings.py): what a season of shops offers. [backtest_football_models.py](scripts/backtest_football_models.py)
  runs model and regression tests.
- **Four-play fairness:** [check_four_play_fairness.py](scripts/check_four_play_fairness.py) plays the real engine (`--learning` for one-play
  decks against each difficulty); step 23's model outside the game is [prototype_four_plays.py](scripts/prototype_four_plays.py). Tests:
  [test_four_play_prototype.py](tests/test_four_play_prototype.py).
- **Art:** [process_player_art.py](scripts/process_player_art.py) (sources in `docs/mockups/balatro/step24b/`), [process_perk_heads.py](scripts/process_perk_heads.py) (every player picture; parts in [arcade_paint.py](scripts/arcade_paint.py), [arcade_bodies.py](scripts/arcade_bodies.py), [arcade_heads.py](scripts/arcade_heads.py), [arcade_helmet.py](scripts/arcade_helmet.py); originals in `docs/art-sources/perk-heads/` and `src/ui/assets/draft_players/`), [process_coach_portraits.py](scripts/process_coach_portraits.py) (originals in `docs/art-sources/head-coaches/`), [process_stat_icons.py](scripts/process_stat_icons.py),
  [process_ui_icons.py](scripts/process_ui_icons.py), [process_upgrade_icons.py](scripts/process_upgrade_icons.py).
- **Test helpers:** [conftest.py](tests/conftest.py) (isolated folders, `--find-slow`, `--shuffle`),
  [football_run_driver.py](tests/football_run_driver.py) (seeded driver, `seeds_first`, `settle_desktop_toss`).

## Common starting points

- **Add a play card:** [football_enums.py](src/engine/football_enums.py), then [football_decks.py](src/engine/football_decks.py).
- **Change a shop screen:** [football_shop_view.py](src/ui/football_shop_view.py), then the run screen and controller to
  `FootballShop`.
- **Change resolution or kicks:** [football_play_resolution.py](src/engine/football_play_resolution.py) or [football_kicking.py](src/engine/football_kicking.py), then
  AI and previews.
- **Add audio:** `DesktopApplication.audio_settings` (`music_gain` / `effects_gain`).
- **Change saved data:** the owner's `to_save_data`/`from_save_data`, [migrations.py](src/persistence/migrations.py), then
  [test_run_save.py](tests/test_run_save.py).
