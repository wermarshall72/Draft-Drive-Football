# System map

Start with [AGENTS.md](AGENTS.md) for the current gameplay direction and
[FUTURE_WORK.md](FUTURE_WORK.md) for incomplete systems and open decisions.
The desktop interactive game is the only client (the old auto-battler and its
terminal client were removed in plan step 17).

## Launch, navigate, or change profile setup

- [src/desktop.py](src/desktop.py) is the `python -m src.desktop` entry
  point (`--data-dir`, `--profile-path`); [src/ui/__main__.py](src/ui/__main__.py) also calls it.
  [DesktopApplication](src/ui/application.py) loads the profile and any saved
  run, constructs screens, starts runs with independent seeds, saves and
  deletes the run (`save_run`, `_forget_run`, `abandon_saved_run`), and
  handles the event loop, scaling, and transitions. [navigation.py](src/ui/navigation.py) switches
  screens; [screens.py](src/ui/screens.py), [layout.py](src/ui/layout.py),
  [widgets.py](src/ui/widgets.py), and [theme.py](src/ui/theme.py) provide
  shared screen, layout, input, and visual components.
- **Styles:** every typeface, font size (`TEXT_n`), corner radius (`RADIUS_n`),
  stroke width (`STROKE_n`), named spacing (gaps, pads, margins), and color lives
  in [style.py](src/ui/style.py), grouped TYPE / SHAPE / SPACING / PALETTE /
  ILLUSTRATIONS for the reskin (plan steps 18-22); screens import names, never
  raw values (geometry inside a layout stays local). [theme.py](src/ui/theme.py)
  derives the team colors from the profile around style's fixed `THEME_*` colors.
- **Redraw and caching:** `DesktopApplication.run` draws and presents a frame
  only after input or when the last frame asked for one, plus one "settle" frame
  each time (a draw may itself fix focus or buttons, as `_set_buttons` does),
  through [frame_clock.py](src/ui/frame_clock.py) (`ticks` / `keep_drawing` while
  something moves: replays and their step animations, the coin spin, flashes,
  card flips, count-ups, the confetti; `wake_at` / `wake_in` for one change at a
  known time: hover-panel delays, a ribbon or banner that expires, the next strip
  callout, the caret blink); an idle screen costs only event polling. Any drawing
  that changes without input must ask there itself (never rely on which clock it
  was given), or its screen keeps the old picture
  (`FootballMatchScreen._request_frames` is the match screen's check).
  [font_cache.py](src/ui/font_cache.py) caches text renders and sizes per font,
  text, colors, and style (`CachedFont`, wrapped inside every `StatIconFont`;
  rendered surfaces are shared and never drawn onto; `font_cache.clear()` runs
  when the window closes). Presenting at exactly 1280x720 copies instead of
  smooth-scaling (identical pixels). See [test_idle_frames.py](tests/test_idle_frames.py).
- [main_menu.py](src/ui/main_menu.py) presents profile status and selects
  difficulty to start a run. Its title is the game name (`GAME_NAME` in
  [screens.py](src/ui/screens.py), also the window caption and the fallback
  `Screen._header`), sized by `title_font` to fit the left panel; the focused
  button shows its outline only. While `DesktopApplication` remembers an unfinished
  run it leads with a focused CONTINUE RUN button whose summary comes from
  [football_run_summary.py](src/ui/football_run_summary.py), and START RUN
  opens a replace-run confirmation drawn with the shared pause-menu panel.
  The remembered run is the in-memory fast path within a session; the disk
  save (see Persistence below) restores it at startup (`continue_run`,
  `remembered_run_summary`, `_load_saved_run`). A `MenuSaveNotice` reports a
  restored backup, damaged save, or unloadable save; unloadable ones add
  ABANDON SAVE and make START RUN confirm first. [main_menu_art.py](src/ui/main_menu_art.py)
  draws its procedural stadium and tints the user-supplied helmet layers in
  `src/ui/assets/menu_helmet_*.png` to the team's primary color.
  The main menu's HOW TO PLAY button (beside SETTINGS) opens
  [how_to_play.py](src/ui/how_to_play.py), one read-only page of short sections
  (`SECTIONS`) in the navy match style; Esc and BACK return to the menu.
  [profile_screen.py](src/ui/profile_screen.py) (route `settings`) creates or
  edits the profile in the `football_ui_kit` stadium style shared with the run
  screens and How to Play (`stadium_backdrop`, the coach-select header, navy
  `draw_card` panels, kit buttons, `draw_message_banner` for save errors), in
  three cards: TEAM (a live helmet preview from
  [team_helmet.py](src/ui/team_helmet.py), which caches the tinted menu helmet
  and draws the initial in the secondary color clear of the facemask; the name
  field; the PRIMARY/SECONDARY toggle; and 30 swatches, the other side's color
  disabled), AUDIO, and GAMEPLAY (only once a profile exists: Help tips' SHOW
  TIPS AGAIN, `DesktopApplication.reset_tips`, and the RECORD PLAYTEST LOG ON/OFF
  row, `PlaytestBinding` / `DesktopApplication.set_playtest_log`, which saves at
  once; see the playtest log under Persistence). Name and colors change only on SAVE PROFILE.
  The Music and Sound effects sliders are one shared widget,
  [volume_slider.py](src/ui/volume_slider.py) (`VolumeSlider`, `SliderInput`,
  `AudioBinding`, and `match_slider_palette`, the one slider look), also used by the pause menu's AUDIO view in
  [football_pause_menu.py](src/ui/football_pause_menu.py) (`draw_pause_audio`).
  Both read and update the one `DesktopApplication.audio_settings`
  (`update_audio_settings`, `music_gain`/`effects_gain`), which saves instantly
  to `settings.json` beside the profile via [audio_settings.py](src/audio_settings.py)
  (defaults on a missing or damaged file; never part of the run save).
  Saving flows through `DesktopApplication` and `ProfileController` to
  validation and JSON storage in [profile.py](src/profile.py); the application refreshes the theme and
  screen data; a remembered run keeps its own team name. `profile.json` has an
  optional `seen_tips` list (`TeamProfile.seen_tips`; missing or malformed means
  none seen). One-time tips live in [football_tips.py](src/ui/football_tips.py)
  (`TipState`, `TIP_TEXT`): the application builds one `TipState` from the
  profile and saves each newly shown tip id; the run screen offers the shop tip
  in the shop header's message spot and the offense, defense, 4th-down, and
  two-point tips over the outcome strip's headline (`MATCH_TIPS`), never during
  replays. Tips never block input; GOT IT, Esc, or making the decision hides
  them, and only one shows at a time. See
  [test_first_time_help.py](tests/test_first_time_help.py) (also the wording,
  tooltips, scouting, and How to Play; the `tips_seen` fixture in
  [conftest.py](tests/conftest.py) is for Esc-driven tests),
  [test_desktop.py](tests/test_desktop.py),
  [test_settings_screen.py](tests/test_settings_screen.py) (helmet, swatches,
  volumes, `settings.json`, the pause AUDIO view),
  [test_profile.py](tests/test_profile.py),
  [test_main_menu.py](tests/test_main_menu.py), and
  [test_pause_menu.py](tests/test_pause_menu.py).

## Follow a run or change a screen

[football_run_screen.py](src/ui/football_run_screen.py) coordinates run
phases, buttons, input, the pause menu, view callbacks, and error display; its
match input, match drawing and tips, and hand-card submissions are the
`RunMatchMixin` in [football_run_match.py](src/ui/football_run_match.py).
It renders controller state and submits actions; football rules and progression
belong in [football_controller.py](src/engine/football_controller.py) (state
views in [football_run_state.py](src/engine/football_run_state.py), save data in
[football_controller_save.py](src/engine/football_controller_save.py)) and the
engine, not Pygame. `begin` resets transient UI state for a new run; `restore`
starts on a run loaded from disk (settled, reopening a pending removal's
Playbook); `resume` returns to a remembered run without resetting it (draft
step, shop sub-screen and pending removal, match with any replay settled,
regular result, and focus). `_submit` calls `on_save_point` after every
successful decision, as does Return to Menu; `show_save_notice` draws the
transient save-failure banner.
[football_pause_menu.py](src/ui/football_pause_menu.py) owns `PauseMenu`
(open state, saved focus, the 3-second two-step QUIT RUN on an injectable
clock, and the AUDIO view's state and focus request), the shared veil/panel/button
drawing, and the PAUSE [ESC] button look.
Every run screen shows PAUSE [ESC] and opens the same menu on Esc (KEEP
PLAYING, AUDIO, RETURN TO MENU, QUIT RUN; the match variant adds DEPTH CHART
and PLAY LOG before AUDIO); AUDIO switches the panel to the volume sliders and
BACK, and Esc/BACK return to the list with focus on AUDIO. Inner popups,
visible inspect panels, and a pending removal take Esc first. FIRED, ELIMINATED, and CHAMPION runs have ended: no pause, and leaving
discards them.
[test_pause_menu.py](tests/test_pause_menu.py) covers the menu, resume, Quit
Run, and the replace-run confirmation.
[test_football_desktop.py](tests/test_football_desktop.py) covers the
headless run flow, navigation, controls, rendering, and reset;
[test_football_ui_interactions.py](tests/test_football_ui_interactions.py)
covers extracted interaction state.

- **Coach and player draft:** [football_coach_view.py](src/ui/football_coach_view.py)
  and [football_player_draft_view.py](src/ui/football_player_draft_view.py)
  render choices and details; [football_draft_interaction.py](src/ui/football_draft_interaction.py)
  tracks coach pair highlighting, the coach inspect panel (`CoachInspection`:
  a hovered coach column/perk row shows that coach; a keyboard-focused pair
  shows both coaches' perk lines and full rules), and
  player-card interaction and cosmetic skin tones. The coach screen uses the
  shared kit look (stadium backdrop, kit panels, team accent only on the active
  pair outline and SELECT PAIR fill); each card shows Depth Chart-style position
  modifiers and one short perk line per coach, and the full rules open in the
  shared `football_inspect` panel (`coach_inspect`, `coach_pair_inspect`). Perk wording has one source,
  [football_coach_perks.py](src/ui/football_coach_perks.py): `coach_perk_short`
  for cards (coach selection and both faces of the Depth Chart coach card),
  `coach_perk_rules` for the panel, and `modifier_text`. The fixed portraits
  and primary-color clothing masks are in `assets/draft_coaches`.
  The player draft uses the same kit header, PAUSE [ESC] spot, and header
  error banner as coach selection. Its sidebar tracker shows each position's
  coach-bonus chip and, once drafted, coached power and partner link
  (`tracker_row`); the active card's partner row is lit
  (`PlayerInspection.partner_row`). Cards show base and coached power
  (`draft_coached_power`, built on the engine's `coached_player_power`, which
  the Depth Chart's Modified Stats also use), a partner callout
  (`partner_callout`), and the perk (name with WITH/limit tags, card line, full
  rules; `draw_perk_heading`) without a popup. Six
  position-mapped, team-colored sprites and a shared Heisman hover/focus pose
  and their masks are in
  `assets/draft_players`; [process_player_art.py](scripts/process_player_art.py)
  prepares the supplied source images. [football_appearance.py](src/engine/football_appearance.py)
  defines appearance descriptors, and the controller retains selected appearances
  by roster position for the current run. Choices pass through the controller to
  [football_team_builder.py](src/engine/football_team_builder.py), using
  [football_coaches.py](src/engine/football_coaches.py) and
  [football_player_catalog.py](src/engine/football_player_catalog.py).
  Each offer (`player_type_offer`) is three distinct types drawn with equal
  odds from the position's seven (six specialists and Basic) in random order;
  each prospect then rolls its stats once (`roll_prospect`: power ±2, volatility
  ±1 point, stamina ±3 points around the type's `base_power` /
  `base_volatility_pct` / `base_stamina_pct`, from the draft RNG, or the AI's
  team's own draft stream in `draft_roster`), and the card, the drafted player, and
  the Depth Chart all show those values. `_validate_catalog` checks at import
  that every specialist's worst roll beats its position's best Basic roll
  (`prospect_score_range`); see [test_draft_prospects.py](tests/test_draft_prospects.py).
  For artwork and fonts, see [coach_art.py](src/ui/coach_art.py),
  [player_art.py](src/ui/player_art.py), and
  [coach_fonts.py](src/ui/coach_fonts.py). Player-perk wording has one source,
  [football_player_perks.py](src/ui/football_player_perks.py) (card line,
  full rules, partner and limit tags, callouts, preview notes). AI drafting is a
  seeded weighted choice that favors partners and deck fit (`draft_weight` in
  [football_ai_draft.py](src/engine/football_ai_draft.py)). See
  [test_football_team_builder.py](tests/test_football_team_builder.py),
  [test_football_coaches.py](tests/test_football_coaches.py), and
  [test_coach_draft_redesign.py](tests/test_coach_draft_redesign.py),
  [test_coach_selection_screen.py](tests/test_coach_selection_screen.py) (perk
  wording, text fit, Depth Chart wording, inspect panel),
  [test_player_draft_redesign.py](tests/test_player_draft_redesign.py)
  (coached power, tracker rows, partner links, text fit), and
  [test_football_player_catalog.py](tests/test_football_player_catalog.py),
  [test_football_player_perk_text.py](tests/test_football_player_perk_text.py), and
  [test_player_art.py](tests/test_player_art.py).
- **Shop and review:** [football_shop_view.py](src/ui/football_shop_view.py)
  renders the shop landing (AP badge, the roster strip, PLAYER UPGRADES 4
  slots, COACH UPGRADES 2 slots, PLAYS & SCHEMES 3x2 grid, kit-style footer)
  using the run's saved appearances and coach assignment. The roster strip
  under the title ([football_shop_roster.py](src/ui/football_shop_roster.py):
  the tall DEPTH CHART button, eight `PositionTileButton`s with head, code,
  and coached power via `format_power`, and `PowerFlashTracker` for the green
  / gold purchase flash) opens the player popup
  ([football_player_popup.py](src/ui/football_player_popup.py): `PlayerPopup`
  state, `draw_player_popup`, the coach and partner lines); the shop view owns
  both and blocks the shop while the popup is open; heads come from
  `player_art.player_head`; tests in
  [test_shop_player_strip.py](tests/test_shop_player_strip.py). Each offer or locked slot is one focusable
  `ShopCardButton` whose `click_rect` is its price button, so only the price
  buys; prices show cost, PURCHASED, or a dimmed cost, and unlocks show a lock
  plus cost or a short reason. Coach cards show a portrait and the short line
  from `COACH_UPGRADE_SHORT_LINES` in
  [football_coach_upgrade_details.py](src/ui/football_coach_upgrade_details.py),
  which also supplies the full detail sections. Play, scheme, bonus, and Remove
  One Card faces come from [football_card_faces.py](src/ui/football_card_faces.py)
  (shared with the Playbook). The rarity-unlock popup (shop before week 3, 5,
  or 7; title and border in the rarity color, one OK) is drawn by
  [football_shop_unlock.py](src/ui/football_shop_unlock.py); the shop view
  opens it from `rarity_unlocking_at`, blocks the shop while it is open
  (`popup_open`), and remembers the closed week for the visit (a new view on
  Continue or restart shows it again); tests in
  [test_rarity_unlocks.py](tests/test_rarity_unlocks.py). [football_inspect.py](src/ui/football_inspect.py)
  owns hover/focus inspect panels (`InspectState`) and their content for
  every card type: a panel appears after a short delay, hides when the pointer
  or focus moves away or on Esc, sits beside its card, and never takes clicks. [football_ui_kit.py](src/ui/football_ui_kit.py) holds the shared
  fonts (`match_font`, `plain_font`), `text_audit`, stadium backdrop, popup panel
  and buttons, kit/painted buttons, card shell, and `rarity_color` (the navy
  palette and `RARITY_COLORS` are in [style.py](src/ui/style.py)).
  [football_review_view.py](src/ui/football_review_view.py) renders the
  filterable 6-column Playbook grid with rarity-colored borders and labels,
  copy badges, inspect panels, and the removal mode's exact-copy REMOVE
  buttons; it delegates the Depth Chart to
  [football_depth_chart.py](src/ui/football_depth_chart.py), which draws staff
  cards, a 4x2 roster with stat icons and pending badges, and a
  STARTING/MODIFIED toggle (also used read-only by the in-match popup). Each
  player and coach card has a flip-arrow button that rotates it to a back face:
  players list their permanent and pending upgrades, partnership, and planned
  perk; coaches list their perk and that side's coach upgrades. Backs never
  drop content: overflow scrolls inside the card (wheel while hovered, Page
  Up/Down/Home/End while its flip arrow is focused) with a scroll bar and MORE
  hint, and front pending chips end in a "+N" chip when they do not all fit. The header's
  Team upgrades button opens a popup with special-teams and program (AP, Bye
  Week) coach upgrades; `coach_upgrade_area` in the coach-upgrade details module
  decides the split. The flip arrow and info icons in `src/ui/assets` come
  from [process_ui_icons.py](scripts/process_ui_icons.py). Review
  filters/scrolling, stat-toggle and flip state, the Team upgrades popup flag,
  and the Playbook's `InspectState` live in
  [football_shop_review.py](src/ui/football_shop_review.py).
  A removal purchase
  opens the same Playbook layout for exact-copy selection or cancellation; the
  coordinator submits the action through the controller to
  [football_shop.py](src/engine/football_shop.py) (`FootballShop`), which owns
  AP, purchases, player upgrades, coach-upgrade effects, decks, repeatable
  bonus-card purchases, and removal validation. Its data types, constants, the
  rarity unlocks by week (`RARITY_UNLOCK_WEEKS`, `unlocked_rarities`), and the
  roster upgrade helpers (`apply_player_upgrade(s)`, `transfer_loss`) are in
  [football_shop_models.py](src/engine/football_shop_models.py); the catalogs
  (plays and schemes with independent 58/24/12/6 playbook rarity rolls, player
  upgrades, Transfers, the run-unique coach upgrades) in
  [football_shop_catalog.py](src/engine/football_shop_catalog.py); offer rolls
  and slot states (`ShopOffersMixin`: `_draw_card` with Remove One Card's own
  `REMOVE_ONE_CARD_CHANCE` pre-roll, `_choose_entry`, `_section_state`) in
  [football_shop_offers.py](src/engine/football_shop_offers.py). A bought play, scheme, or bonus card stays in
  its slot as purchased until Next Day (each slot is its own offer: another slot
  showing the same card stays buyable; the view buys the clicked slot by index)
  or the next visit, like player upgrades; other shop sections keep their
  existing rarity weights. Remove One Card
  is a Rare shop-only service, not a deck
  card. Its 192 individual-player cards apply permanent upgrades to the roster
  and retain temporary upgrades as pending run-local state. The shop state
  projects raw run and next-match roster effects and
  coach-adjusted next-match effects; the Depth Chart separates pending
  summaries from permanent modified stats, with combined effects in details.
  [football_rules.py](src/engine/football_rules.py) shares the coach
  bonus, cap, and baseline player-stat calculations with these projections.
  Power projections exclude energy (tired players), partnership, and scheme.
  Player-upgrade cards show the stat icon and nominal value plus the duration
  icon, with no stat or duration words;
  [football_player_upgrade_details.py](src/ui/football_player_upgrade_details.py)
  formats pending changes and roster values in Depth Chart details.
  [text.py](src/ui/text.py) wraps text. See
  [test_football_shop_screens.py](tests/test_football_shop_screens.py) for the
  shop landing, price states, inspect panels, rarity colors, text fit, Depth
  Chart, and removal flow;
  [test_football_playbook_view.py](tests/test_football_playbook_view.py) for
  Playbook filtering, rarity colors, removal mode, inspect panels, and bounds.
  Every card face (hand, shop, Playbook) is drawn by
  [football_card_faces.py](src/ui/football_card_faces.py): `CardFace` /
  `draw_card_face` (RUN / PASS / DEFENSE CALL / BONUS band, biggest-fit name,
  two position rows with optional 4-segment energy bars and a perk star, stats
  cells), the `play_face` / `scheme_face` / `bonus_face` / `shop_face`
  builders, and the small `draw_identity_tile` / `draw_mini_face` used by
  inspect panels, piles, and popups; there is no card art. See
  [test_football_shop.py](tests/test_football_shop.py), and
  [test_football_coach_upgrades.py](tests/test_football_coach_upgrades.py).
- **Stat icons:** [stat_icons.py](src/ui/stat_icons.py) wraps every UI font (built only in
  [screens.py](src/ui/screens.py) and [coach_fonts.py](src/ui/coach_fonts.py)) so any rendered or
  measured text (renders and sizes cached by `font_cache.CachedFont`) places the
  Power, Stamina, or Volatility icon from `assets/stat_icons/` inline
  before its word, except inside a play / defense-call / bonus card name (Power Toss); text
  without those words renders unchanged. Assets come from
  [process_stat_icons.py](scripts/process_stat_icons.py); see
  [test_stat_icons.py](tests/test_stat_icons.py) and
  [test_playtest_quick_fixes.py](tests/test_playtest_quick_fixes.py).
- **Match and results:** [football_match_screen.py](src/ui/football_match_screen.py)
  composes the 1280x720 match layout (92px scoreboard, 286px field, 64px
  outcome strip, hands in the middle 60% and deck/discard piles in each outer
  20%), owns playback and popup state, and forwards choices to the run screen
  through `MatchActions`; the run screen only submits them to the controller.
  The fixed rectangles and `MatchActions` are in
  [football_match_layout.py](src/ui/football_match_layout.py); the coin-toss and
  2:00-warning popups are `MatchAlertsMixin` in
  [football_match_alerts.py](src/ui/football_match_alerts.py); the pause, Depth
  Chart, Play Log, and pile popups, the kick menu, the perk tray, and card
  tooltips are `MatchOverlaysMixin` in
  [football_match_overlays.py](src/ui/football_match_overlays.py).
  [football_match_events.py](src/ui/football_match_events.py),
  [football_match_lines.py](src/ui/football_match_lines.py), and
  [football_match_replay.py](src/ui/football_match_replay.py) are pure: they
  turn recorded events into absolute-yard play lines (lines: run red, pass blue,
  other grey; incomplete X, turnover/return, blocked, scoring end-zone flash),
  outcome-strip wording (events), and period banners, the 2:00 warning, the
  rival drive result box, and display snapshots (replay), including a
  kickoff-pending view in place of the placeholder drive the simulator records
  between a score and its automatic kickoff. `why_line(match, index)` gives a
  snap's WHY reason (`Outcome.why`), drawn after the detail on the strip
  (`_draw_detail` in [football_match_outcome.py](src/ui/football_match_outcome.py))
  and in the Play Log row. `clock_note(match, index)` gives the short-clock
  reason ("5 S · INCOMPLETE", "8 S · HURRY-UP", "CLOCK STOPPED AT 2:00",
  "CLOCK RAN OUT"; plan step 14), joined before any period end; the strip keeps
  that tail readable (`Outcome.tail`, `_fit_detail`).
  [football_match_playback.py](src/ui/football_match_playback.py) replays
  multi-event updates one event per second, blocks input until done or skipped,
  and always replays a match's final events before the result screen; its
  label counts only snaps and kicks, and hands, piles, and opponent counts are
  dimmed (they already show the post-replay decks). A rival drive's replay
  stops before the possession change (`rival_drive_end` in the events module:
  kickoff after a score, punt, turnover, failed fourth down, missed field goal;
  none for halftime, the end of the game, or a defensive touchdown) and opens
  the drive result box (`box_open`). A possession change on the snap that ends
  a period keeps its headline, adds the period end (`period_end_label`) to the
  detail, and shows KICKOFF at halftime or CONTINUE into overtime, never TAKE
  THE BALL (every box in overtime says CONTINUE); `outcome` adds the same "· HALFTIME" to the strip and Play Log; `release` plays the held events as one
  step, and the drive chart (`chart_range`, built from every event since the
  drive began, so Green Dog splits are included; `drive_chart_lines`) stays
  until the human's next play. The field's bottom-right SKIP button (SKIP TO
  END OF DRIVE for rival drives, S key) stops at the box; `finish` (used by
  `settle` when leaving the match) skips the box, so a resume goes straight to
  the decision. The two-minute warning (plan step 14) pauses playback right
  after the event that stopped the clock at 2:00 (`warnings`, `warning_reached`,
  `warning_open`, `close_warning`; SKIP stops there before the box; a new match
  key takes `pending_warning` from the events, so a resumed run shows a warning
  that was still owed); the match screen draws the popup
  ([football_two_minute.py](src/ui/football_two_minute.py)) and handles its
  keys and outside click (`_handle_warning_event`). Tests:
  [test_two_minute_warning.py](tests/test_two_minute_warning.py). The COIN
  TOSS popup (plan step 15) is
  [football_coin_toss.py](src/ui/football_coin_toss.py) (`toss_view`,
  `pending_toss`, `draw_toss_popup`, `draw_coin`; the shared alert look is
  `draw_alert_frame` in the two-minute module); the match screen works out the
  view each frame (`update_toss`, `toss_showing`), owns the spin timer and
  closed rival results (`toss_spin`, `toss_closed`), routes every input to it
  (`_handle_toss_event`: H / T, arrows, Enter, clicks, a click or Enter to
  skip the spin, Esc to pause), and calls `MatchActions.coin_toss` /
  `toss_choice`; the run screen holds first-time tips behind it. Toss events
  and defense calls are never replayed (`is_quiet` in the events module).
  Overtime wording: `period_label` ("OT1"), `log_period_label` ("OVERTIME ·
  ROUND 2"), `round_banner`, `toss_outcome`; the scoreboard shows the round
  and "1ST / 2ND POSSESSION" (`overtime_possession_number`). Tests:
  [test_coin_toss_popup.py](tests/test_coin_toss_popup.py). [football_match_drive.py](src/ui/football_match_drive.py) draws
  the SKIP button and the translucent result box (headline, conversion or
  turnover subline, team-colored outlined scores, grey KICKOFF / TAKE THE BALL /
  CONTINUE button; Enter or Space presses it); `draw_drive_chart` in the field
  module stacks one line-and-symbol row per play (no text tags). See
  [test_rival_drive_end.py](tests/test_rival_drive_end.py).
  [football_match_scoreboard.py](src/ui/football_match_scoreboard.py) draws
  badges, scores, clock, situation, and the opponent's face-down hand counts
  (never identities); [football_match_field.py](src/ui/football_match_field.py)
  draws turf, markers, the human's own active defense call tag (never the
  rival's), and the latest play line;
  [football_match_outcome.py](src/ui/football_match_outcome.py) draws the
  result and the fourth-down, conversion, Challenge, and Skip buttons, plus the
  defense call's prompt, sub-line, and `scouting_line` (the rival's most-owned
  offensive family from its whole deck, never its hand; `reserve_right` keeps
  room for the KICK button);
  [football_match_kick.py](src/ui/football_match_kick.py) draws the downs 1-3
  KICK button (`kick_ready`, `kick_button_rect`), its dropdown (PUNT, KICK FG
  with `field_goal_odds`), and the YES/NO confirmation; the match screen opens
  them as `PopupState` kinds `KICK_MENU` / `KICK_CONFIRM` (`open_kick_menu`,
  `choose_kick`, `_handle_kick_event`: K, arrows, Enter, Esc, click outside) and
  YES calls `MatchActions.early_kick`;
  [football_match_hand.py](src/ui/football_match_hand.py) draws both hands
  (only the group for the current decision is selectable; two-point tries use
  offensive play cards), live yard/clock previews, bonus cards, the ACTIVE
  scheme slot, the basic-run fallback slot when the offensive hand has no
  play card and no playable bonus card (`needs_offense_fallback`; a bonus-only
  hand must play a bonus card, prompt from `status_prompt`), and per-group scrolling that reveals a playable card once per
  decision. Live yards (including two-point tries) come from the blind
  `calculate_blind_play_estimate`, and hovering or focusing an offense card
  shows a compact tooltip over the strip (`tooltip_lines`: expected yards, miss
  or fumble chance, clock, "Rival call: secret"; `draw_card_tooltip` in the
  match screen). The rival's defense call is secret: no card says it is stopped;
  [football_match_piles.py](src/ui/football_match_piles.py) draws draw and
  discard piles; [football_match_popups.py](src/ui/football_match_popups.py)
  draws the in-match Depth Chart (temporary upgrades labeled active this match), the play log,
  and read-only pile lists (the match pause menu is the shared
  `football_pause_menu` panel with Depth Chart and Play Log added).
  [football_match_interaction.py](src/ui/football_match_interaction.py)
  tracks drag, drop areas, and group scroll. Colors come from
  [style.py](src/ui/style.py); fonts and the `text_audit` fit recorder from the
  shared [football_ui_kit.py](src/ui/football_ui_kit.py).
  [football_result.py](src/ui/football_result.py) owns the full-screen
  result (no shared app header): a compact GAME/round FINAL header, scoreboard
  hero with WIN/LOSS banner and OT label, a verdict ribbon (next shop, FIRED,
  PLAYOFFS, BYE WEEK, ADVANCES, ELIMINATED, or CHAMPIONS), team stats, the
  10-week season tracker (WK1-WK10 tiles) with the 3-strike loss meter (the playoff path once
  the bracket exists), and the primary action plus PAUSE [ESC] while the run
  continues; ended playoff runs add VIEW BRACKET. The CHAMPION result's primary button is
  CONTINUE, which opens [football_champion.py](src/ui/football_champion.py)
  (`FootballChampionView`, `playoff_path`; the run screen's `celebration_open`
  UI flag, `_open_celebration`): NATIONAL CHAMPIONS, helmet, drawn trophy,
  confetti and streamers on an injectable clock, record, seed, and playoff
  path, with RETURN TO MAIN MENU and VIEW BRACKET (Esc on its bracket returns to
  it; Esc on the celebration goes to the menu). See
  [test_champion_screen.py](tests/test_champion_screen.py). An injectable clock drives a
  score count-up that never blocks the button; the Bye Week week-10 result
  never shows the retained previous match.
  [football_ai_team_colors.py](src/ui/football_ai_team_colors.py) turns an AI
  team's color ids into display colors (`opponent_colors`, neutral steel when
  there is no team) and the two-color `draw_team_chip`; the scoreboard helmet,
  rails, and card backs, the AI end zone and markers, the result hero, stat
  bars, and season-tracker/playoff-path rival tags, the bracket rows, and the
  shop header's next-opponent card (left of the AP badge, labeled by
  `game_label`: WEEK 05 or the playoff round) use it (see
  [test_football_ai_team_colors.py](tests/test_football_ai_team_colors.py)).
  [football_playoff_bracket.py](src/ui/football_playoff_bracket.py) draws the
  eight-team bracket; the run screen shows it (`bracket_open`, a UI-only step)
  between a result and the next playoff shop, or from an ended run's result. [football_result_stats.py](src/ui/football_result_stats.py)
  is the pure team-stat helper (offensive snaps only, Challenge-overturned
  plays and two-point tries excluded). The run screen routes result phases
  to `_draw_result_screen`. Tests include
  [test_football_result_screen.py](tests/test_football_result_screen.py)
  (variants, Bye Week, playoff path, text fit, count-up),
  [test_football_playoff_bracket_view.py](tests/test_football_playoff_bracket_view.py),
  [test_football_result_stats.py](tests/test_football_result_stats.py),
  [test_football_match_presentation.py](tests/test_football_match_presentation.py)
  (lines, wording, playback), [test_football_desktop.py](tests/test_football_desktop.py)
  (hands, piles, popups, strip decisions, text fit), and
  [test_football_ui_interactions.py](tests/test_football_ui_interactions.py).

## Change cards, simulation, or progression

- **Play and scheme cards:** [football_enums.py](src/engine/football_enums.py)
  defines actions, the six families (three runs and three passes, `RUN_FAMILIES` /
  `PASS_FAMILIES`), and matchups; [football.py](src/engine/football.py) card
  copies and deck/match state;
  [football_roster.py](src/engine/football_roster.py) players and rosters (spec:
  [docs/play-rebalance-proposal.md](docs/play-rebalance-proposal.md));
  [football_decks.py](src/engine/football_decks.py) defines the 36-play,
  24-scheme, and six-bonus-card catalogs plus the starter decks. The shop adds
  repeatable owned copies and removes explicitly selected copies. The
  controller passes those decks into the simulator, which deals and cycles
  match hands (`HandsMixin` in [football_hands.py](src/engine/football_hands.py):
  `_deal_deck`, `_cycle_played_card`, `_draw_one_into_hand`; bonus effects in
  `resolve_bonus_card`, `BonusCardsMixin` in
  [football_bonus_cards.py](src/engine/football_bonus_cards.py)). Each bonus-card copy is once per half
  (each overtime round is its own half): `used_bonus_copies` in
  [football_perk_context.py](src/engine/football_perk_context.py) rebuilds the
  uses from events, `used_bonus_copy_ids` keeps played copies in the discard
  pile and out of every draw and reshuffle, and the discard-pile popup tags them
  (`USED_TAG` in [football_match_popups.py](src/ui/football_match_popups.py);
  tests in [test_bonus_card_half_limit.py](tests/test_bonus_card_half_limit.py)). Every card replaces itself in its own
  hand; Draw bonus cards add one extra offensive or defensive card with no
  hand-size cap, and the hand UI shrinks then scrolls to fit. Each drive's end
  trims (never tops up) the offense's offensive hand to three and the defense's
  defensive hand to two (`_end_drive`, `_normalize_hand`; a challengeable human drive end keeps one Challenge card), so a discarded
  defense call stays gone until the redeal (`NOTHING_TO_DISCARD` marks a
  discard with nothing to take); halftime and
  every overtime round redeal instead (`_reset_for_period_boundary`, which also resolves the
  second-half kickoff by `opening_possession`). Challenge restores
  football state while retaining the post-play clock, card cycling, and event
  history; it also covers the human's own missed/blocked field goals and
  blocked punts (`_resolve_kick` keeps the pre-kick snapshot,
  `kick_challenge_pending`; the controller's `choose_fourth_down` /
  `choose_early_kick` open the prompt; tests in
  [test_kick_challenge.py](tests/test_kick_challenge.py)). A rival may also own bonus cards it bought (never Challenge). UI calls use
  copy IDs, including two-point selections. See
  [test_football_play_catalog.py](tests/test_football_play_catalog.py),
  [test_football_decks.py](tests/test_football_decks.py),
  [test_football_bonus_cards.py](tests/test_football_bonus_cards.py), and
  [test_football_shop.py](tests/test_football_shop.py).
- **Resolution and AI:** [football_simulator.py](src/engine/football_simulator.py)
  holds `FootballMatchSimulator` (its init and save data, the coin toss, defense
  calls, Green Dog, Hard's defense reset, and period boundaries), built from
  mixins: `PlayResolutionMixin` in
  [football_play_resolution.py](src/engine/football_play_resolution.py)
  (`resolve_offensive_play`, with the big-play roll), `HandsMixin`
  ([football_hands.py](src/engine/football_hands.py)), `BonusCardsMixin`
  ([football_bonus_cards.py](src/engine/football_bonus_cards.py): bonus effects
  and Challenge rollback), `KickingMixin`
  ([football_kicking.py](src/engine/football_kicking.py): field-goal odds,
  blocks, kickoffs, punts, field goals), and `ConversionsMixin`
  ([football_conversions.py](src/engine/football_conversions.py)). The
  per-family `FAMILY_PROFILES` risk and big-play model (tackles for loss,
  breakaways), the rule constants, and coach-upgrade math are in
  [football_rules.py](src/engine/football_rules.py); matchup power in
  [football_matchup.py](src/engine/football_matchup.py); estimates
  (`FootballPlayEstimate.big_play_chances`, `clean_yards`, the blind estimate,
  `blind_player_perks`) in [football_estimates.py](src/engine/football_estimates.py);
  the clock in [football_clock.py](src/engine/football_clock.py); periods,
  overtime, the toss winner, possession changes, `defense_reset_allowed`, and
  event recording in [football_match_flow.py](src/engine/football_match_flow.py). Every clock subtraction uses `run_clock` / `clock_used` (the 2:00
  stop; `is_two_minute_warning`, `full_clock_seconds`). `playable_bonus_copy_ids`
  / `bonus_card_required` decide when a bonus-only hand must play a bonus card
  instead of the fallback (`_select_offensive_card` raises;
  `FootballAI._forced_bonus_card`; tests in
  [test_bonus_only_hand.py](tests/test_bonus_only_hand.py)). Fourth-down and early (downs 1-3) punts and field goals share
  `_resolve_kick` (`resolve_fourth_down`, `resolve_early_kick`; the event's
  `kick_down` marks an early kick); `field_goal_success_probability` falls to
  0% at `FIELD_GOAL_MAX_DISTANCE`. The AI's early field goal is
  `FootballAI.wants_early_field_goal` (the last-chance kick,
  `_last_chance_field_goal` / `_longest_snap_clock`, and overtime's tied 3rd
  down), returned by `choose_action` as a `FootballFourthDownAction` during a
  play call; its end-of-half and overtime 4th-down choices are
  `_situational_fourth_down` (plan step 16). Tests:
  [test_early_kicks.py](tests/test_early_kicks.py),
  [test_ai_kicking.py](tests/test_ai_kicking.py). The coin toss and college
  overtime (plan step 15): `resolve_coin_toss` / `resolve_toss_choice` (the
  coin from the saved `_toss_rng`; events carry `toss_result` / `toss_winner`;
  `toss_winner(state)`), `FootballAI.choose_toss_choice`, the controller's
  `call_coin_toss` / `choose_toss` (`FootballHumanDecision.COIN_TOSS` /
  `TOSS_CHOICE`); `_advance_period_if_expired` sends a tied regulation to the
  overtime toss, and every overtime drive end goes through
  `_overtime_after_drive` (`_overtime_second_team_leads`,
  `overtime_round_offense`, `overtime_possession_number`); `run_clock` runs no
  clock in overtime. Tests:
  [test_coin_toss_overtime.py](tests/test_coin_toss_overtime.py) (helpers in
  [overtime_helpers.py](tests/overtime_helpers.py); `receive_opening_kickoff` /
  `settle_desktop_toss` in the run driver settle a toss in older tests); families, big plays, and the
  version 7 migration: [test_play_rebalance.py](tests/test_play_rebalance.py).
  Strategy build step 1 (docs/strategy-proposal.md §4): each
  `FootballFamilyProfile` also holds `open_yards` and the stopped pass's
  `stopped_sack` / `max_sack`; the estimate's `sack_probability` (0 on two-point
  tries) is rolled before the catch in `resolve_offensive_play`. Tests:
  [test_strategy_swings.py](tests/test_strategy_swings.py). Step 2 (§2): the
  rival's memory of the offense's last 6 snaps is
  [football_habits.py](src/engine/football_habits.py) (`recent_families`,
  `habit_shares`, `blend_guess`); `FootballAI.offense_guess` and
  `_choose_defensive_scheme` use it for every drive-start call, and a Hard AI's
  one silent mid-drive change is `choose_defense_reset` →
  `FootballMatchSimulator.reset_defense` (allowed by `defense_reset_allowed`;
  recorded as the snap event's `defense_reset`; `active_scheme_copy_id` and the
  perk context read it), called from the controller's `_advance_match` and the
  measurement script's `_play_out`. Tests:
  [test_rival_habits.py](tests/test_rival_habits.py). Step 3 (§5): setups and the
  repeat penalty are [football_setups.py](src/engine/football_setups.py)
  (`SETUP_RULES`, `setup_effect`, `set_up_families`), applied in
  `calculate_play_estimate` from its drive events (`current_drive_events`);
  the AI uses them in `_setup_play_bonus` (Standard) and `offense_guess`
  (Hard's chain bonus). Tests: [test_setups.py](tests/test_setups.py). Step 4 (§7): per-player
  energy is [football_fatigue.py](src/engine/football_fatigue.py)
  (four bars: `match_energy`, `team_energy`, `power_kept`,
  `player_power_kept`, labels, `energy_before_events`, `average_drive_power`
  and `restored_drive_power` for the AI shop), applied through `calculate_match_play_estimate`
  (`rested_defense` for the blind estimate) into `calculate_matchup_power`;
  every bonus card gives both teams a bar back and the energy cards (Breather,
  Water Break, Second Wind; `offense_bars` on `FootballBonusCardDefinition`,
  `ENERGY_BONUS_ACTIONS`, `bonus_offense_bars` in
  [football_decks.py](src/engine/football_decks.py)) more to the team that
  played it (`_bonus_refill`, team from `bonus_card_owners`);
  the hand cards draw the bars (`football_card_faces.py`; refilled segments
  flash green, `HandView._update_flash` with `refill_flash_start`), and the tooltip
  line and Depth Chart row are
  [football_match_energy.py](src/ui/football_match_energy.py). Tests:
  [test_tired_players.py](tests/test_tired_players.py),
  [test_energy_cards.py](tests/test_energy_cards.py).
- **Player perks:** the typed catalog (`FootballPlayerPerk`, kind, limit, values)
  is in [football_player_catalog.py](src/engine/football_player_catalog.py);
  `FootballPlayerPerkKind` is in [football_enums.py](src/engine/football_enums.py)
  and `FootballPerkActivation` (recorded on events and play results) in
  [football.py](src/engine/football.py).
  [football_perk_context.py](src/engine/football_perk_context.py) rebuilds
  per-team drive/half/game history from events (`perk_history`, `team_perks`)
  and computes estimate perks (`estimate_perk_inputs`: power, counters, yards,
  odds) that `calculate_match_play_estimate` applies for resolution with the
  real call. `calculate_blind_play_estimate` (with `defense_call_weights`) in
  the simulator averages it over the defender's owned calls for previews and
  AI offense, which never read the opposing active call;
  `scheme_keyed_defense` marks the perks whose firing depends on a call
  (blind previews drop them; the match UI hides them when the call is the
  AI's). `resolve_offensive_play` applies resolution perks in the
  proposal's order (reroll, swaps, yards, spot with the defense last, clock,
  cards); drive-start perks run in `select_defensive_scheme`; kick perks use
  `kick_rush_bonus` and `range_denial_yards`; Green Dog is
  `FootballAwaitedAction.GREEN_DOG_DECISION` / `resolve_green_dog`. AI Read
  Keys, Green Dog, and Keep Read logic are in
  [football_ai_defense.py](src/engine/football_ai_defense.py) and
  [football_ai_offense.py](src/engine/football_ai_offense.py).
  Match UI: callouts and Play Log text in
  [football_match_events.py](src/ui/football_match_events.py) (`shown_activations`
  and `shown_perk_effects` hide what would reveal the rival's call; the rival's
  scheme and Green Dog events read "<RIVAL> SET THEIR DEFENSE" / "CHANGED THEIR
  DEFENSE"), the tray, Read Keys, and Green Dog panels in
  [football_match_perks.py](src/ui/football_match_perks.py), preview notes in
  [football_match_hand.py](src/ui/football_match_hand.py). The tray
  (`PERK_TRAY_RECT` in the match screen; `tray_perks`, `draw_perk_tray`) shows a
  chip for every perk the human's roster carries, offense on the top row and
  defense below, limited perks with a status dot. Chips are focusable buttons
  after the hand: hover/focus shows `draw_tray_tooltip` under the scoreboard
  after the inspect delay, and click/Enter toggles `draw_perk_popup` (full
  rules, partner, limit, status) that takes keys and clicks until Esc, Enter,
  or a click outside closes it, so it never makes a decision or advances a
  replay (`FootballMatchScreen.toggle_perk_popup`).
  See [test_football_player_perks.py](tests/test_football_player_perks.py)
  (helpers in [perk_helpers.py](tests/perk_helpers.py)) and
  [test_football_perk_ui.py](tests/test_football_perk_ui.py), and
  [test_secret_defense.py](tests/test_secret_defense.py) (no reveal anywhere,
  blind estimate, blind AI offense, the tray). The AI is `FootballAI` in
  [football_ai.py](src/engine/football_ai.py) (`choose_action`, the toss, save
  data) with mixins for offense
  ([football_ai_offense.py](src/engine/football_ai_offense.py): play calls,
  two-point cards, bonus cards), defense
  ([football_ai_defense.py](src/engine/football_ai_defense.py): calls, habits,
  Green Dog, the defense reset), and kicking
  ([football_ai_kicking.py](src/engine/football_ai_kicking.py)); difficulty and
  tuning constants are in [football_ai_settings.py](src/engine/football_ai_settings.py)
  (the week-by-week difficulty offsets are `difficulty_power_offset`) and drafting
  in [football_ai_draft.py](src/engine/football_ai_draft.py) (`draft_roster`). It
  drafts AI rosters and selects actions, including
  its bought bonus cards (`choose_bonus_card`: one per snap, each copy once per
  half, none when trailing late; discards early while the opponent holds a
  call, Offensive Draw on 3rd down or inside the 40, Defensive Draw when its
  defense hand is short, an energy card when it would restore its own bars + 1
  (never at a drive's first snap), held cards spent in the last 240 s of a half;
  `resolve_bonus_card` is side-aware, Challenge human-only). Rivals are built by
  [football_ai_shop.py](src/engine/football_ai_shop.py): `build_rival` (its
  draft plus a simulated shopping history through the real `FootballShop`,
  `deck_owner="ai:<team_id>"`), `FootballAIShopPolicy` (per-difficulty
  shopping), `stable_seed`, and `RIVAL_BUILDER_VERSION`
  ([docs/ai-shopping-proposal.md](docs/ai-shopping-proposal.md); tests in
  [test_ai_shopping.py](tests/test_ai_shopping.py)). The controller advances AI turns until a human decision
  and pauses for an available turnover Challenge before continuing; it routes
  an available touchdown Challenge from conversion decisions through the same
  simulator rollback path. Typed
  coach-upgrade effects travel in the match snapshot and are shared by
  resolution, previews, and relevant AI field-goal estimates. See
  [test_football_simulator.py](tests/test_football_simulator.py),
  [test_football_ai.py](tests/test_football_ai.py),
  [test_football_coach_upgrades.py](tests/test_football_coach_upgrades.py), and
  [test_football_models.py](tests/test_football_models.py).
- **Transfers** (spec: [docs/transfers-proposal.md](docs/transfers-proposal.md)):
  the catalog side is in [football_player_catalog.py](src/engine/football_player_catalog.py)
  (`TRANSFER_PLAYER_TYPES`, the eight never-drafted Very Rare types, kept out of
  `PLAYER_TYPES_BY_POSITION` but in `PLAYER_TYPES_BY_ID` / `PLAYER_TYPES_BY_PERK`;
  `TRANSFER_BASE_STATS` with the +10% / +20% rule checked by
  `_validate_transfer_stats`; `roll_transfer_stats`, `transfer_player`,
  `FootballTransferPick`) and `FootballPlayer.transfer` / `FootballTransferTier`
  in [football_roster.py](src/engine/football_roster.py) /
  [football_enums.py](src/engine/football_enums.py). The shop holds
  `TRANSFER_CATALOG` ([football_shop_catalog.py](src/engine/football_shop_catalog.py), 48
  Rare + 8 Very Rare cards, `FootballTransfer` on the card; their tiers follow
  the rarity unlocks, Rare from week 5 and Very Rare from week 7), the one-entry-per-position draw (`_choose_entry`), each
  visible offer's rolled stats (`_roll_transfer_stats`, saved as
  `transfer_offer_stats`), the purchase (`_sign_transfer`), and
  `FootballShopState.transfer_loss` / `transfer_player`; the controller's
  `buy_shop_card` makes the signed player the slot's starting player. The
  eight perks resolve in `estimate_perk_inputs` (Film Study) and
  `resolve_offensive_play` (the rest). UI:
  [football_transfer_view.py](src/ui/football_transfer_view.py) (popup wording
  "Are you sure you want to replace your QB - Mesh Reader?", the ribbon, stat
  arrows, loss lines, and `draw_transfer_confirm`); the shop view owns the popup
  state (`open_confirm`, `confirm_open`, `take_focus_request`, which the run
  screen consumes) and the card face (`_paint_transfer`); `transfer_inspect` in
  the inspect module (a bought card, `transfer_signed`, reads SIGNED and its panel
  describes only the player who joined); the gear overlay `transfer_gear` /
  `draw_draft_player(transfer=)` in [player_art.py](src/ui/player_art.py), also
  used by the Depth Chart (ribbon and a tier row on the back) and the perk tray
  tooltip's TRANSFER tag. Rivals sign Transfers in their simulated shopping
  (`football_ai_shop.py`). `scripts/measure_football_balance.py --transfers` gives
  Team A Transfers. See [test_transfers.py](tests/test_transfers.py).
- **Run progression:** [football_controller.py](src/engine/football_controller.py)
  connects draft, shop, simulator, AI, results, subsequent shops, and the
  playoffs (weeks 11-13). Player-facing labels come from `game_label` in
  [football_playoffs.py](src/engine/football_playoffs.py) (WEEK 07, or the
  round name after week 10); `game_number` is that schedule week.
  It tracks actual games played separately from scheduled games skipped by
  Bye Week, and keeps a read-only per-game `season_history`
  (`FootballSeasonGame`: W/L with score and overtime flag, or BYE). Pending player upgrades are applied to the human match roster and
  cleared only when a match result is recorded, not on a Bye Week;
  [football_result.py](src/ui/football_result.py) renders the
  week-10 skip without a fabricated score. The playoff bracket
  ([football_playoffs.py](src/engine/football_playoffs.py): seeding,
  pairings, AI-vs-AI results, `game_label`) is created when the regular
  season ends and saved with the run; every rival, playoff ones included, comes
  from `build_rival` in `_start_match` (its roster, decks, and
  `team_b_coach_upgrades`; the playoff step is added there). AI team identities (name,
  abbreviation, colors) come from the catalog in
  [football_ai_teams.py](src/engine/football_ai_teams.py): the controller draws
  20 teams at run start (`draw_run_ai_teams`; ten scheduled rivals, then ten
  reserves, skipping the human's name and profile primary color), exposes
  `opponent_team` and `regular_season_teams` on its state, and passes
  `playoff_pool` (played rivals plus reserves) to the bracket. See
  [test_football_ai_teams.py](tests/test_football_ai_teams.py). Coach upgrades are implemented as
  an initial catalog. The controller routes Green Dog offers (`respond_to_green_dog`,
  `FootballHumanDecision.GREEN_DOG`). See
  [test_football_controller.py](tests/test_football_controller.py),
  [test_football_playoffs.py](tests/test_football_playoffs.py), and
  [test_football_coach_upgrades.py](tests/test_football_coach_upgrades.py).

## Persistence and tooling

[src/persistence/](src/persistence/__init__.py) does all save-file I/O and
imports no Pygame. [paths.py](src/persistence/paths.py) resolves the per-OS
app-data folder (`APP_DATA_NAME`, `DDF_DATA_DIR`, `app_data_dir`), resolved on
each call;
[atomic_io.py](src/persistence/atomic_io.py) writes temp-fsync-replace files
(also used by [profile.py](src/profile.py), whose `default_profile_path`
copies a legacy `~/.cfb-auto-battler` profile once, and whose `ProfileController`
and `MainMenuState` give the desktop its profile load/create/save and menu data);
[run_save.py](src/persistence/run_save.py) owns `RunSaveStore`, the
checksummed envelope, `run.json`/`run.backup.json` rotation, load fallbacks
(`LoadResult`/`LoadStatus`), moving damaged or abandoned files aside, and the
`save_run`/`load_run`/`delete_run` helpers; [migrations.py](src/persistence/migrations.py)
holds `CURRENT_SCHEMA_VERSION` and the `N -> N+1` registry (version 2 added
the match's `opening_possession` and per-event perk activations; version 4
replaced `opponent_name` with the run's `ai_teams` draw and the bracket's
placeholder names with catalog `team_ids`; version 5 saves each mid-draft
prospect's rolled stats in the team builder's `current_offer`; version 7 is the
play-family rebalance: `_migrate_6_to_7` converts the 12 retired play ids in
offensive decks, shop offers and purchases, and match events, keeping copy ids,
and adds the play result's optional `breakaway`; version 8 (Transfers) rewrites
nothing: a player may carry `transfer`, the shop `transfer_offer_stats`;
version 9 (AI shopping) adds the run's `rival_builder`; version 10 (the
rival learns your habits) rewrites nothing: a snap event may carry
`defense_reset`; version 11 (coin toss and college overtime) adds the
simulator's `toss_rng` and sends a match saved in the old sudden-death
overtime to a fresh round 1 with its toss pending). The engine owns
the payload: `to_save_data`/`from_save_data` on the controller, team builder,
shop, AI, simulator, and match models in [football.py](src/engine/football.py)
(match event and state save data in [football_match_save.py](src/engine/football_match_save.py)),
with shared helpers and `UnsupportedSave` in [save_data.py](src/engine/save_data.py).
See [test_run_save.py](tests/test_run_save.py) (round trips, determinism,
envelope, atomic writes, migrations), [test_run_save_desktop.py](tests/test_run_save_desktop.py)
(restart, Continue Run, replace, quit, failures, notices),
[test_persistence_paths.py](tests/test_persistence_paths.py), the seeded
driver [football_run_driver.py](tests/football_run_driver.py) (with
`seeds_first` for cheap seed searches), the shared week-13 rival builds in
[rival_cache.py](tests/rival_cache.py), and
[conftest.py](tests/conftest.py), which isolates every test's folders and
holds the suite options (`--find-slow`, `--shuffle`, parallel worker sizing;
the quick group is `-m "not slow"`, see AGENTS.md "Development and Tests" and
[test-suite-report.md](docs/test-suite-report.md)).
[test_persistence_paths.py](tests/test_persistence_paths.py) also checks the
desktop entry point's data folder and that no module holds a writable path
inside the repo.

**Playtest log** (opt-in, Settings > RECORD PLAYTEST LOG, off by default; how
to use it: [docs/playtest-checklist.md](docs/playtest-checklist.md)): the switch
is `record_playtest_log` in `settings.json`, read and written by
[playtest_settings.py](src/playtest_settings.py) (volumes and the switch share
the file through `update_settings_file` in [audio_settings.py](src/audio_settings.py),
so neither drops the other's keys). [playtest_log.py](src/persistence/playtest_log.py)
does the file I/O: one JSON Lines file per run in `<app-data>/playtest/`
(`playtest_dir`, resolved when used), named `<UTC date>_run-<run id>.jsonl`
(`FootballGameController.run_id`, from the AI seed, not saved), appended line by
line, every error swallowed. [playtest_recorder.py](src/playtest_recorder.py)
builds the events (`PlaytestRecorder`: run_start/resumed, draft, shop, match,
bye, session_end, run_end) from the immutable state views, with `ActiveClock`
(active time pauses for the pause menu, an unfocused or minimized window, and
120 s without input; wall time is kept too). `DesktopApplication` drives it
(`playtest_frame` each frame with `FootballRunScreen.playtest_activity`,
`playtest_event` for input and focus, the run screen's `on_decision` hook,
`_playtest_begin` / `_playtest_end_session`), and any recorder error only stops
the log. Match stats (snaps, gain buckets, drives, scoring drives, three-and-outs)
come from the pure [football_match_stats.py](src/engine/football_match_stats.py),
also used by `measure_football_balance.py --season`.
[summarize_playtest_log.py](scripts/summarize_playtest_log.py) (standard library
only) prints the plain-text report. See [test_playtest_log.py](tests/test_playtest_log.py).

[backtest_football_models.py](scripts/backtest_football_models.py) runs model
and full regression tests; [measure_football_balance.py](scripts/measure_football_balance.py)
measures seeded interactive matchups and games (points, yards per snap,
turnovers, 20+/40+ gains, breakaways) (`--perks on|off` compares
player perks; with perks on it reports each perk's fire rate against its tier;
`--season --rivals shopping|legacy --runs N --workers W` plays whole seasons
with a Standard-shopping human proxy (`--proxy standard|greedy|mixer` picks
how it calls plays; `greedy` is the difficulty yardstick) and reports win
rates by week bucket, how often the proxy ran into the rival's call, the
playtest log's match stats by week bucket (scoring-drive rate, points per drive,
three-and-outs, yards per snap, gain buckets), rival Transfers and coach
upgrades by week, and the week-13 build time).
Test setup and launch commands
are in [README.md](README.md).

## Common starting points

- **Add a play card:** start with action/family mappings in
  [football_enums.py](src/engine/football_enums.py) and the catalog in
  [football_decks.py](src/engine/football_decks.py); follow it through the
  shop, simulator, and catalog/deck tests above.
- **Change a shop screen:** start in [football_shop_view.py](src/ui/football_shop_view.py)
  (offer-card painters in [football_shop_card_paint.py](src/ui/football_shop_card_paint.py))
  or [football_review_view.py](src/ui/football_review_view.py); trace actions
  through the run coordinator and controller to `FootballShop`.
- **Change match resolution or special teams:** start in
  [football_play_resolution.py](src/engine/football_play_resolution.py) or
  [football_kicking.py](src/engine/football_kicking.py) (the simulator's mixins;
  see "Resolution and AI"), then check AI,
  previews, and simulator/controller tests for affected behavior.
- **Adjust profile setup:** start in [profile_screen.py](src/ui/profile_screen.py),
  then follow save and validation through `DesktopApplication`,
  and `ProfileController` in [profile.py](src/profile.py).
- **Add audio playback:** read `DesktopApplication.audio_settings` (or
  `music_gain` / `effects_gain`); volumes come from [audio_settings.py](src/audio_settings.py)
  and the shared slider in [volume_slider.py](src/ui/volume_slider.py).
- **Add run state or change the save format:** add the field to the owning
  engine object's `to_save_data`/`from_save_data`, bump the schema version and
  add a migration in [migrations.py](src/persistence/migrations.py), then
  extend [test_run_save.py](tests/test_run_save.py).
