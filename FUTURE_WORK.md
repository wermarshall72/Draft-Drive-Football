# Future Work

This tracker records unfinished redesign work and open decisions. It is not a
commitment to implement every idea as written. Update it when work is completed
or the design changes.

## Project plan (agreed 2026-11-27)

Work through these in order; update the list as steps finish or change.

1. [x] Quick polish batch: game name, FOCUS tag, extra-point wording, the
   "THEIR SCHEME IS HIDDEN" strip line, and the rival drive chart and result
   box.
2. [x] Draft fix: every offer slot can be any player type (Basic included)
   with equal odds; Basic is the weakest on stats; each specialist gets stats
   that fit its type. ("Draft" item under First-time player evaluation.)
3. [x] Kick menu on any down, with a YES/NO confirmation popup (Planned
   features).
4. [x] Play-family rebalance, proposal then build: three runs and three
   passes, about 10% harder offense (Planned features). Before Transfers, so
   their perks fit the final play types.
5. [x] Transfers, proposal then build (Planned features).
6. [x] AI shopping parity, proposal then build, with Transfers included
   (Planned features).
7. [x] Strategy build (2026-11-29 to 2026-12-06;
   [docs/strategy-proposal.md](docs/strategy-proposal.md), decisions in §17-18,
   build order in §16). Built: bigger swings and the WHY line, rival habits
   (Hard's one silent mid-drive change), setups and the repeat penalty, tired
   players in four bars with one card face everywhere
   ([docs/card-energy-redesign-proposal.md](docs/card-energy-redesign-proposal.md)),
   12-minute halves, and retuned rival offsets (held from week 3: Easy +3.75,
   Standard +0.5, Hard +0.25; the greedy stand-in wins 74.6 / 59.8 / 45.4%).
   Dropped: card traits (step 5), the STOPPED N TIMES line, and every habit
   hint. Bonus cards are once per half per copy (measurements in git history,
   commit 8c1c00d). First Hard playtest (2026-12-06, run ca8ef116): FIRED 2-3,
   35 active minutes over 5 weeks (7.0 a week; draft 6.3, shops 2.0 a visit,
   matches 3.8), 5.4 vs 6.8 yards a snap, 39% vs 48% scoring drives.

Remaining plan (reprioritized 2026-12-06 after the Hard playtest). Order:
zero-risk fixes first; every rule that changes balance before the shop
redesign (so the layout is drawn around the final shop contents) and before
the retune (so it is tuned once); the tutorial last among game changes, so its
text describes final rules. Each step is its own prompt, playtested before
the next.

8. [x] Quick fixes from the Hard playtest (built 2026-12-06).
   - Card names containing "Power" (Power Toss, Power Run) show the power
     stat icon (a bicep) because the name font swaps the word "power" for
     the icon (`StatIconFont`); card names must use plain text
     (`without_stat_icons`) everywhere a card name is drawn.
   - Whole-number yards on the match screen only: the hand card number
     (4.4 -> 4), the tooltip ("~6 yds expected"), and any other yardage shown
     during a match. The shop, Playbook, and inspect panels keep one decimal.
   - Built: `StatIconFont` leaves stat words inside catalog card names as
     text (every caller, mixed lines included); `whole_yards` / `format_yards`
     in `football_match_events.py` round half up (a gain short of the line
     toward zero); the scoreboard, kick menu, and kick results use the same
     half-up rounding. See `tests/test_playtest_quick_fixes.py`.
9. [x] Energy from bonus cards, and energy cards (built 2026-12-06). No save
   change (energy is rebuilt from events; new card ids only).
   - Every bonus card played (Draws, Discards, Challenge, the new energy
     cards) gives every player on both teams +1 bar (nobody plays during the
     break), capped at 4. The human's refilled segments flash green (0.6 s,
     after either team's card) and their own strip / Play Log lines add
     "+1 STA" ("+2 / +3 / +4 STA" for the energy cards, nominal even when
     capped); bonus-card text calls a bar "stamina".
   - Breather (Uncommon), Water Break (Rare), Second Wind (Very Rare): +1 / +2
     / +3 bars to all 8 players of the team that plays it on top of the +1
     (that team +2 / +3 / +4, the rival +1), 2 AP, ids `breather`,
     `water_break`, `second_wind`. The AI plays one when it would restore
     its own bars + 1 to its offense, or in the late-half window when anyone
     on offense is below 4 (never at a drive's first snap). Its shop does not
     value the shared +1 and values an energy card's own bars with
     `restored_drive_power` (`ENERGY_CARD_EXTRA_LOST`).
   - Choices made in the build (2026-12-06, the both-teams rule and wording
     confirmed by the user): the bonus box keeps the short effect with its
     stamina ("+1 EXTRA PLAY · BOTH +1 STA", "YOU +2 STA · RIVAL +1 STA");
     the full sentences ("Both teams get 1 stamina back.", "Your team gets 2
     stamina back, the rival 1.") are the catalog descriptions (shop and
     inspect panels), because the Discard sentences cannot fit a 72 px box.
     The bonus box no longer splits a word mid-way on 75 px cards.
   - Measured (`measure_football_balance.py --season --proxy greedy`, 40
     seasons per difficulty, offsets unchanged): wins vs Easy / Standard /
     Hard 66.2 / 51.5 / 44.6% (step 6: 74.6 / 59.8 / 45.4%). Bonus cards
     played per game, proxy; rival: 6.7-6.9; 6.2-9.2 (was about 1.7-1.9), of
     which Breather 3.0-3.1 / Water Break 1.8 / Second Wind 0.7 (proxy; the
     rivals 2.4-3.4 / 1.3-1.9 / 0.5-0.8). Played cards with a TIRED player:
     11% proxy, 8-12% rival (was 19-25%). Yards per snap proxy; rival: 6.44;
     5.85 / 6.59; 6.34 / 6.17; 6.47. (The first build, +1 for the playing
     team only and valued by the AI shop, gave 68.5 / 49.4 / 46.7% and 9-12
     bonus plays a game.) Energy cards are strong buys for everyone, which
     narrows the gap to Standard and Easy; the retune (step 23) should look
     at energy-card values or limits before the offsets.
10. [x] Rarity unlocks by week, for every shop item and for AI rivals'
    simulated shops. Shops before weeks 1-2: Common only; Uncommon from the
    shop before week 3, Rare from week 5, Very Rare from week 7; playoff
    shops have everything. Inside the unlocked rarities the weights keep
    today's proportions. Counted by week, so a Bye Week does not shift it.
    A one-time popup in the shop when a rarity unlocks ("UNCOMMON CARDS
    UNLOCKED"). Knock-on rules: coach upgrades still open at the shop before
    week 4 but only the 7 Uncommon ones until week 5; Rare Transfers move
    from week 4 to week 5; Very Rare Transfers, Bye Week, and the Very Rare
    energy card from week 7. The popup is derived from the week (decided
    2026-12-06; nothing saved, no format bump): it shows on entering the
    unlock shop, and again if the run is resumed in that shop.
    - Built (2026-12-06): `RARITY_UNLOCK_WEEKS`, `unlocked_rarities`, and
      `rarity_unlocking_at` in `football_shop.py`; `_draw_card` filters by
      the unlocked rarities in first offers, Next Day rerolls, and slot
      unlocks. Plays & Schemes rolls `PLAY_SCHEME_RARITY_WEIGHTS` over the
      unlocked rarities only, so the early shops always show a Common card.
      Remove One Card ignores the lock: while it can be offered it gets its
      own 4% pre-roll per slot (`REMOVE_ONE_CARD_CHANCE`, its old share as
      one of three Rare cards) and those 4 points come out of the Rare
      weight, so with everything unlocked every card keeps its old odds.
      `TRANSFER_FIRST_GAME` is gone (the Rare / Very Rare unlocks gate
      Transfers). Saved offers stay as saved, `rival_builder` stays 1 (as in
      step 9), and a match in progress keeps its rival. The popup is
      `src/ui/football_shop_unlock.py` (title and 3 px border in the rarity
      color, one OK; Enter, Esc, or a click outside closes it); the shop view
      remembers the closed week for the visit, so the Depth Chart / Playbook
      round trip does not show it again, and Continue or a restart does.
    - Measured (`measure_football_balance.py --season --proxy greedy`, 40
      seasons per difficulty, offsets unchanged; the proxy shops through the
      same locked shop): wins vs Easy / Standard / Hard 71.7 / 51.2 / 48.5%
      (step 9: 66.2 / 51.5 / 44.6%). By week bucket 1-3 / 4-6 / 7-10 /
      playoffs: Easy 66.7 / 65.8 / 79.4 / 72.5% (step 9, re-run: 58.3 / 56.7
      / 68.8 / 80.0%), Standard 46.7 / 47.5 / 58.1 / 50.0% (48.3 / 50.0 /
      53.1 / 54.2%), Hard 50.8 / 51.7 / 51.2 / 39.2% (44.2 / 45.8 / 45.0 /
      43.3%). A bucket of 40 seasons has about ±4-5 points of noise. Bonus
      cards played per game, proxy; rival: 5.1-5.2; 4.3-6.6 (step 9:
      6.7-6.9; 6.2-9.2), since energy cards and Draws arrive later. Played
      cards with a TIRED player: 14-15% proxy, 12-17% rival (was 11%; 8-12%).
      Rival Transfers now start at week 6 (5-12% of rivals) instead of week 5.
      Easy and Hard rivals lost more early strength than the proxy did
      (Easy +5.5 and Hard +3.9 points overall, Standard unchanged); the
      retune (step 23) starts from these numbers.
11. [x] Shop layout and player popup (built 2026-12-06, commit c570ac0). Layout A of [docs/shop-layout-proposal.md](docs/shop-layout-proposal.md),
    with the position tiles restyled in grey glass (your review): a roster
    strip under the title (a tall DEPTH CHART button and eight tiles with the
    player's head and coached power to one decimal; a purchase that raises a
    tile flashes it green, a temporary power upgrade gold "+1 NEXT"), shorter
    offer boxes, and a player popup (sprite, perk, DRAFTED -> NOW stats,
    upgrades, coach bonus, partner with an ACTIVE count; prev/next and
    Left/Right wrap; Esc, close, or a click outside). The Depth Chart's power
    now reads to one decimal too. Built first: duplicate Plays & Schemes
    offers are separate offers (buying one no longer spends the other).
    Possible follow-up: let the in-match Depth Chart open the same popup.
Second Standard playtest (2026-12-06, run f4f7285e, commit 7bbde91):
CHAMPION 7-2 with one Bye Week, 46 active minutes (3.6 a week; draft 2.6,
shops 12.6, matches 31.0). Feedback reprioritized the rest (2026-12-07):
test speed first (every later step is checked faster), then the rule
changes, clock and overtime before the AI kicking logic that depends on
them, the code cleanup once the rules are final, the retune after every rule
change (so it is tuned once), and the menu and teaching screens last so they
show the final game. Each step is its own prompt, playtested before the next.

12. [x] Faster tests: quick and full test groups, parallel runs, and dropping
    old tests that guard nothing (the full suite took 11 minutes on
    2026-12-06, up from about 5). Done 2026-12-06: pytest-xdist runs the
    suite on every core by default, `-m "not slow"` is the quick group, 22
    duplicate or pixel-pinning tests were deleted and the slowest made
    cheaper; numbers, commands, and every cut are in
    [docs/test-suite-report.md](docs/test-suite-report.md).
13. [x] Bonus-only hand fix (built 2026-12-07, with step 14; no save change).
    The basic fallback run is allowed only when the offensive hand holds no
    play card and no playable bonus card (in hand, not Challenge, not used
    this half, at the owner's offensive play decision); the human sees only
    the bonus cards and "PLAY A BONUS CARD TO DRAW A PLAY", and the AI must
    play one first, overriding its holds (its end-of-half field goal still
    comes first). A bonus card still costs 10 s with 10 s or less left (your
    decision). Two-point tries and Challenge-only or used-only hands keep the
    fallback. See `tests/test_bonus_only_hand.py`.
14. [x] Two-minute warning (built 2026-12-07; no save change). In each
    regulation half the first clock-using action that would cross 2:00 stops
    at exactly 2:00 (`run_clock`, one helper for every clock subtraction),
    with nothing else about the action changed; once per half, never in
    overtime or on conversions. A "2:00 WARNING" popup (title, "2:00 LEFT IN
    THE 1ST HALF", OK; Enter, Space, Esc, or a click outside) shows after the
    human's play or pauses a rival drive replay (SKIP stops there first). It
    is derived from the events: a run saved while it is open shows it again.
    Short snaps now say why on the strip and in the Play Log: "5 S ·
    INCOMPLETE", "8 S · HURRY-UP", "CLOCK STOPPED AT 2:00", "CLOCK RAN OUT".
    Known edge: closing the popup and then leaving with Return to Menu (or
    declining a Challenge prompt) before making another choice, then
    restarting the game, shows it once more, since nothing is saved. See
    `tests/test_two_minute_warning.py`.
15. [x] Coin flip and college overtime (built 2026-12-07; save format 11).
    Before every opening kickoff the human calls heads or tails in a COIN TOSS
    popup (a ~1.5 s spinning coin; a click or Enter skips it); the winner
    picks RECEIVE or KICK OFF (the rival 50/50 on its own AI stream), which
    sets `opening_possession`. Overtime has its own toss (OFFENSE FIRST /
    DEFENSE FIRST; the AI takes defense first) and is college style: no
    clock, one drive each from the opponent's 25 per round, the order
    alternating; the second team taking the lead ends it at once (no try after
    a go-ahead touchdown), a defensive score ends it, and a tied round redeals
    and refreshes per-half uses. The toss is rebuilt from events and the coin
    comes from a saved stream, so a run saved mid-toss shows the same result.
    A match saved in the old sudden-death overtime restarts at round 1 with
    its toss pending. Known edges: a Challenge is not offered on a play that
    ended the round or the game (the period-change rule); like the 2:00
    warning, a rival-won toss result closed and then left via Return to Menu
    before the next choice shows once more on restart. See
    `tests/test_coin_toss_overtime.py` and `tests/test_coin_toss_popup.py`.
16. [x] Smarter AI end-of-game kicking (built 2026-12-07; AI decisions only,
    every difficulty, no random draws; rules in AGENTS.md's early-kicks
    bullet). Week 6 of the second playtest had the rival trail 9-10 in range
    and run out the clock. Now its last chance in a regulation half (the next
    snap of its longest card could end the half; the 2:00 stop never counts)
    is a kick on any down: 2nd half tied or down 1-3 at a 10% chance, leading
    only at 50%, 1st half at 50%. In overtime the first team goes for it on
    4th and 4 or less in range, else kicks; the second team kicks tied on 3rd
    down (50%) and tied or down 1-3 on 4th (30%); it never punts there. The
    kick comes before any bonus card. `measure_football_balance.py --season`
    counts "missed last chances" (100 runs x 13 weeks per rival, proxy;
    rival, before -> after):
    - greedy proxy: Easy 44; 42 -> 1; 1, Standard 41; 38 -> 0; 2, Hard
      37; 31 -> 1; 0. Proxy win rate 0.717 / 0.542 / 0.469 -> 0.710 / 0.545 /
      0.458.
    - standard proxy: Easy 25; 30 -> 0; 2, Standard 62; 39 -> 0; 0, Hard
      51; 32 -> 0; 1. Proxy win rate 0.728 / 0.547 / 0.448 -> 0.713 / 0.558 /
      0.464.
    The few left are snaps that ran longer than the AI's clock read: the
    rival defense's Keep It Inbounds adding seconds to a completion, and a
    pass under Hurry-Up Captain (read as 8 s) that was intercepted and used
    its full card time. The spec reads only the AI's own cards and Hurry-Up;
    counting those would be a later tweak.
    Found on the way and fixed (2026-12-08): a bonus card that ran out the
    1st half (a forced one with 10 s or less) was recorded after the halftime
    reset, so its copy, redealt for the 2nd half, still counted as used that
    half and could not be played. `resolve_bonus_card` now records the bonus
    event before the period-boundary reset, as a snap does (bonus card, then
    the redeal and the 2nd-half kickoff or the overtime toss), so the copy is
    playable again; tests in `tests/test_bonus_card_half_limit.py`. A match
    saved with the old order keeps the old result for that copy (dead until
    the next redeal). The AI also picks only playable copies
    (`playable_bonus_copy_ids`; the bug had crashed a balance run). A rival
    bonus card that runs out the half still shows no drive result box
    (`rival_drive_end` looks only at snaps and kicks), as before.
17. [ ] Big cleanup: remove unused code, speed up slow paths, and trim the
    docs (AGENTS.md, SYSTEM_MAP.md, this file) so prompts are shorter and
    cheaper to run. In three parts:
    - [x] Part A, the code cleanup (2026-12-09; no rule, random-stream, or save
      change, no schema bump). A throwaway fingerprint (20 seeded full runs
      through the controller, drafts to playoffs, save/load every 40 decisions,
      hashing every match's events, each save's JSON, and the final state)
      matched after every part. Removed: the terminal client and the old
      auto-battler (`src/main.py`, `src/application.py`, `src/db/`, and
      `units` / `shop` / `simulator` / `game_run` / `coaching_actions` in
      `src/engine/`, with their 8 test files); the desktop's profile and menu
      data moved to `ProfileController` / `MainMenuState` in `src/profile.py`;
      the game no longer has any code for `cfb_battler.db` (an existing file is
      left alone). Dead code (vulture/pyflakes from a temp folder): unused
      functions, constants, state-view fields, theme colors, parameters,
      imports, and the `football_match_palette` re-export module. Split (no
      shims, saved ids unchanged): `football_simulator.py` (4,035 lines) into
      the simulator core plus rules, clock, matchup, estimates, match flow, and
      mixins for hands, bonus cards, kicking, conversions, and play
      resolution; `football.py` into enums, roster, and match save data;
      `football_shop.py` into models, catalog, and an offers mixin;
      `football_ai.py` into settings, draft, and offense / defense / kicking
      mixins; `football_controller.py` into the run-state views and a save
      mixin; and the match events, match screen, shop view, and run screen UI
      files. No source file is over about 800 lines. Speed (results
      unchanged): event-history caches keyed by the events tuple's identity
      instead of its hash (`_events_memo` in `football_perk_context.py`), a
      cache for `coach_upgrade_magnitude`, the AI shop's per-family values
      cached by roster (`_family_values` in `football_ai_shop.py`), the Standard
      AI reading the blind estimate's perks without building six estimates
      (`blind_player_perks`), and a leaner deck validation.
      `measure_football_balance.py --season --runs 20`: 279 s -> 80 s (CPU
      230 s -> 74 s), same output. Full suite on a loaded machine, back to back
      with the old tree: 304 s -> 192 s (2,889 -> 2,823 tests; the legacy tests
      are gone); the slowest test 62 s -> 28 s. src/ 39,131 -> 37,459 lines,
      tests/ 34,565 -> 32,861.
    - [x] Part B, lighter drawing and one style file (2026-12-09; presentation
      only, every screen pixel-identical: a throwaway tour of 65 screenshots
      (menu, settings, coach pick, draft, shop with inspect and player popups,
      Depth Chart, Playbook, coin toss at four spin times, offense and defense
      with hover, kick menu and confirm, pause, Play Log, replay at four times,
      drive box, 2:00 warning, results, bracket, champion at three times, a
      transition) matched byte for byte after every change). The run loop now
      skips a frame when nothing changed: it draws after input or when the last
      frame asked through `src/ui/frame_clock.py` (`keep_drawing` while something
      moves, `wake_at` for a hover delay, an expiring ribbon or banner, the next
      strip callout, the caret blink). Text renders and sizes are cached per
      font, text, colors, and style (`src/ui/font_cache.py`), and presenting at
      exactly 1280x720 copies instead of smooth-scaling. CPU per frame with the
      dummy driver, the real loop, before -> after: idle menu 6.3 -> 0.15 ms,
      settings 5.2 -> 0.4 (caret), coach 6.5 -> 0.2, draft 7.1 -> 0.2, shop
      6.6 -> 0.2, Depth Chart 8.9 -> 0.2, Playbook 5.1 -> 0.2, match offense 5.9
      -> 0.2, defense 5.9 -> 0.2, results 4.5 -> 0.2; animating frames (coin
      spin, replay) stay about 6.4 ms, drawn every frame as before, while a
      draw alone got cheaper (Depth Chart 6.3 -> 2.3 ms, draft 4.0 -> 1.9).
      Every typeface, font size (`TEXT_n`), corner radius (`RADIUS_n`), stroke
      width (`STROKE_n`), named spacing, and color moved to `src/ui/style.py`
      (TYPE / SHAPE / SPACING / PALETTE / ILLUSTRATIONS; values unchanged; the
      numeric token names say their current value). Not done: caching card faces
      or other layers, because blending a cached transparent layer can round
      alpha differently from drawing directly, so animated frames would no longer
      be pixel-identical.
      Follow-up fixes (2026-12-10) for four stale pictures: focus was drawn one
      frame late (the loop now draws a "settle" frame after every frame that
      input or an animation asked for, then goes idle), the CONFIRM QUIT countdown
      and the champion celebration froze (both now ask for frames themselves,
      whatever clock they are given), and a coin spin ending under a popup missed
      its last frame. Also, a paused match no longer wakes for the strip's perk
      callouts. Checked by a throwaway fuzz test: the real loop with a fake clock
      and seeded random input, drawing every frame vs skipping, gave the same
      window on all 248,178 ticks (72 runs over every screen). The last raw font
      sizes, stroke widths, radii, and the helmet's white moved to `style.py`.
    - [ ] Part C: restructure and trim the docs (AGENTS.md, SYSTEM_MAP.md, this
      file).

Retro pixel-art reskin (added 2026-12-09): every screen gets the 8-bit look
of the user's mockups (coach pick, player draft, shop, and match screens;
saved from the "Retro 8-bit game UI mockups" chat; save the mockup code in
`docs/mockups/` before step 18). It comes after the cleanup, so the prompts
are smaller and skip dead screens, and before the retune and playtests, so
the playtests cover the look that ships and How to Play pictures the final
screens. Presentation only: no rule, save, or balance change. Each step is
mockups first and playtested like the others. Mockup details that do not
match the game (TIMEOUTS on the scoreboard; a DRAFT / WK1-3 / BOWL tracker for
a 10-week run plus 3 playoff rounds) are settled in each step's questions.
18. [ ] Reskin 1, the style kit: a pixel font with a license that allows a
    Steam release (for example Press Start 2P or Silkscreen, both SIL Open
    Font License), the color palette, and shared panel, button, tag, and stat-bar
    styles, plus the run tracker along the top. Applied where the shared
    widgets already draw; the screens follow in steps 19-22.
19. [ ] Reskin 2: coach pick and player draft.
20. [ ] Reskin 3: the shop, with the Depth Chart, Playbook, player popup,
    and the shop popups (rarity unlock, Transfer confirm).
21. [ ] Reskin 4: the match screen and its popups (coin toss, 2:00 warning,
    kick confirm, rival drive box, Play Log, pause).
22. [ ] Reskin 5: everything else: the main menu (the old main-menu redesign
    step), settings, results, the playoff bracket, and the champion screen.
23. [ ] Difficulty retune and playtests (the old step 7 items). Re-measure
    after steps 9-16, retune the rival offsets toward the greedy stand-in
    winning about 75 / 60 / 45%, then a full Standard and a full Hard run
    with the playtest log on ([docs/playtest-checklist.md](docs/playtest-checklist.md)).
    The second playtest won the title on Standard, so Standard likely needs
    to be harder.
    Open items it covers:
    - Run length: revisit the 15-30 minute goal rather than cutting weeks,
      replays, or shops (decided 2026-12-06); the Hard log projects about
      70 active minutes for a 10-week run.
    - Easy's early weeks play about as hard as Standard's; slow Easy's ramp
      rather than lowering its held +3.75.
    - Mixing barely pays (the mixer stand-in does no better than greedy);
      look at the habit read or setup sizes before the power offsets.
    - Rivals have no fatigue logic on defense; revisit only if a rival
      visibly wilts. Since step 9 every team plays many bonus cards (about
      6-9 a game, mostly energy cards); decide whether that is too many
      (energy-card values, a per-deck limit) before retuning the offsets.
    - AI shopping dials, Transfer strength, rare and Very Rare perk values,
      playoff difficulty, whether Hard feels distinct, and the coach
      mismatches from the rebalance.
    - Test player: `test_run_save.py` pins the old Easy / Standard offsets
      because the random test driver rarely survives; a smarter driver would
      remove the pin. `summarize_playtest_log.py`'s 12-minute projection only
      fits pre-step-6 logs.
    - Card faces: the tooltip keeps "~" on its yards; long names on 72 px
      cards are squeezed to 75% width. Bracket (C4) lasts until halftime but
      docs/player-perks-proposal.md still says "until its drive ends".
24. [ ] How to Play walkthrough, mockups first: pages with a picture of each
    screen, highlights, and NEXT buttons: coach pick, player draft, three
    shop pages (player upgrades, plays and schemes, coach upgrades), offense
    plays, bonus cards, defense calls, and special teams.
25. [ ] First-run coach tips: one-time tips in the first match, each at its
    moment (first repeat call, first tired player, first rival drive, first
    energy card, first rarity unlock...), dismissed once and remembered in
    the profile; they can point to the How to Play walkthrough. Covers
    habits, secret stops, setups and repeats, tired players, and energy cards.
26. [ ] Audio: the looping song and sound effects, once the files exist.
27. [ ] Visual polish: halftime moment, temporary vs permanent
    upgrade look, result-screen bar colors, coach pairs sharing a coach
    (whatever the reskin, steps 18-22, did not already cover).
28. [ ] More content: plays and schemes, coach upgrades, group upgrades,
    saving AP between shops.
29. [ ] Release prep: Steam Cloud and the remaining small decisions.
30. [ ] Player-vs-player: saved team snapshots played by the AI, a shared
    store, and matching by week and strength (needs the final AI from steps
    13-23).

## Player redesign

- [x] Propose and approve six specialized player types per position, plus a
  basic type. Each specialist has a same-side partner position and a distinct
  proposed perk; the basic type has neither.
- [x] Agree on the partnership bonus and its stacking formula, including the
  130% cap for combined coach and player partnership bonuses.
- [x] Implement the approved player catalog, draft offers, partnership effects,
  AI roster generation, and player-selection UI.
- [x] Review and approve the proposed player perks. Initially, show them as
  text only; their effects do not execute in matches.
- [x] Redesign the specialist perks so each one meaningfully interacts with
  play calling, cards, yards, clock, or turnovers
  ([docs/player-perks-proposal.md](docs/player-perks-proposal.md)).
- [x] Make player perk descriptions fully readable: a card line on draft cards
  and Depth Chart fronts, the full rules in the draft perk box and on card backs.
- [x] Implement the approved player perk effects for both teams, with typed
  activations on match events, outcome-strip callouts, Play Log entries,
  preview notes, ready/used badges, Read Keys (L4), and Green Dog (L6).
- [x] Bring Bait & Jump (C6) and Keep Read (R2) back into their Rare tier: both
  are now once per half (C6 4.7 → 1.9, R2 2.8 → 1.8 fires per game; proposal §8).
- [ ] Balance follow-up for the least frequent rare perks (proposal §8): Kick
  Rush (D5), Range Denial (S6), Pass Pro (O1), Fall Forward (R6), and Hold the
  Front (D1). Revisit after human playtesting; values are unchanged.
- [x] Limit bonus cards to once per half: each copy once per half (overtime
  is one half), Challenge included; a played copy stays in the discard pile,
  tagged USED · BACK AT HALFTIME, out of every reshuffle until the redeal.
  Uses are rebuilt from events, so nothing new is saved. Measurements are
  under Project plan step 23.
- [ ] Playtest the end-of-drive hand reset with Draw bonus cards, Hold the
  Front, Outlet Repeat, and Fit & Shed, whose extra cards now last one drive.
- [ ] Decide whether the AI should read Read Keys during a Green Dog swap too
  (the human's Green Dog panel already shows the revealed hand) and whether the
  Easy AI should keep using the estimate rule for Green Dog.
- [x] Define and implement the approved Option / Spread fourth-down perk:
  +1 yard on a non-turnover run or completed pass when going for it. This value
  is provisional and should be revisited during balance work.
- [ ] Revisit shop upgrade balance (stat upgrade sizes and costs) in Project
  plan step 23. The AI offsets were retuned with AI shopping (see Planned
  features).

## Later game systems

- [x] Implement the recurring three-part pre-game shop framework with shared
  AP, seeded rarity offers, player upgrades, and permanent slot unlocks.
- [x] Add the individual-player Power, Stamina, and Volatility upgrade
  catalog, including run-long and next-match effects.
- [ ] Design and implement group/all-position and synergy player upgrades;
  these are deferred beyond the individual-player catalog.
- [x] Add an initial named offensive-play and defensive-scheme catalog to the
  shop, with exactly 36 offensive plays (six per family) and 24 defensive
  schemes (four per family). Preserve stable identities, family contributors,
  neutral expected-yardage estimates, play clocks, and scheme counters; retain
  six-card starter decks and the four-card deck minimum.
- [x] Add six human-only tactical bonus cards with Uncommon, Rare, and Very
  Rare shop offers, independent per-slot rarity rolls, repeatable owned copies,
  cross-deck draws, opponent-hand discards, and Challenge rollback. Keep
  Remove One Card a Rare shop-only service, not a playable deck card.
- [x] Implement match-local hands, draw/discard cycling, empty-hand fallbacks,
  period-boundary resets, a shared active-hand UI, and hand-limited AI choices.
- [x] Make offensive and defensive hands independent: every played card replaces
  itself, Draw bonus cards add one extra card with no hand-size cap, and
  halftime/overtime redeal to three and two.
- [x] Reset hands at the end of each drive: the offense's offensive hand returns
  to three and the defense's defensive hand to two (random trim with the deck's
  own RNG, or a refill), after any two-point try.
- [x] End the drive at halftime and open period 2 with a kickoff by the team
  that received the opening kickoff.
- [x] Resolve "Go For It" through a normal offensive card play using the active
  defensive scheme; failed fourth-down plays turn the ball over at the play
  spot, while punts and field goals remain separate special-teams actions.
- [x] Restore two 900-second regulation periods and apply each offensive card's
  clock duration; incomplete passes, turnovers, untimed conversions, special
  teams, and actions without a duration have explicit clock behavior.
- [x] Make two-point attempts use a legal current-hand card for both the human
  and AI, preserving deck cycling and the empty-hand basic-run fallback.
- [x] Resolve blocked punts and field goals through deterministic-seedable
  recovery and return outcomes, including return touchdowns and conversion
  sequences.
- [x] Use the same context-aware coach-perk matchup estimates in play
  resolution, Hard AI decisions, and desktop previews.
- [x] Add shop Depth Chart and Playbook review screens and a match UI for the
  human hand, card selection, matchup previews, and drag/drop calls.
- [x] Redesign the match screen: navy stadium theme, detailed scoreboard and
  field, latest-play lines colored by run/pass/other, an outcome strip that
  also holds fourth-down/conversion/Challenge calls, sequential AI playback
  with Skip, both hands visible, an ACTIVE scheme slot, deck/discard piles,
  opponent hand counts, and a pause menu with Depth Chart and Play Log.
- [x] Redesign the pre-match shop, Depth Chart, and Playbook in the match-screen
  style: cost-only price buttons, one rarity palette (Rare blue), icon-only
  player upgrade cards, coach short lines, shared play/scheme card faces, and
  hover/focus inspect panels with the full rules.
- [x] Keep purchased plays, schemes, and bonus cards visible as purchased until
  Next Day; replace the Depth Chart details page with flippable player and
  coach cards and a Team upgrades popup.
- [x] Redesign the post-game result screen in the match-screen style: full
  screen scoreboard hero, run/pass team-stat comparison from the play log, a
  10-game season tracker with a 3-strike loss meter (backed by a read-only
  per-game controller history), and distinct Run Over, Playoffs, and Bye Week
  endings.
- [x] Replace the legacy "End this run?" dialog with one pause menu on every
  run screen (KEEP PLAYING, RETURN TO MENU, two-step QUIT RUN; the match adds
  DEPTH CHART and PLAY LOG), PAUSE [ESC] buttons, and an in-memory Continue
  Run on the main menu with a replace-run confirmation.
- [x] Redesign the coach selection screen in the match-screen style: kit
  panels and stadium backdrop, Depth Chart-style modifiers, one short perk line
  per coach (shared with the Depth Chart coach cards), and hover/focus
  inspect panels with the full perk rules.
- [x] Redesign the player draft screen in the match-screen style: kit header
  and PAUSE [ESC] placement shared with coach selection, a draft tracker with
  each position's coach bonus, coached power, and partner links, candidate
  cards showing base and coached power plus a callout for an already-drafted
  partner, and display names such as "Basic O-Line" for basic players.
- [x] Save the single active run to disk so it survives closing and reopening
  the game: a versioned, checksummed JSON save in the OS app-data folder,
  written atomically after every decision and on Return to Menu or quit, with
  a rotated backup, step-by-step schema migrations, exact random-number state,
  and safe handling of missing, damaged, newer-version, and unloadable saves.
  The team profile moved to the same folder.
- [x] Move the legacy SQLite snapshot database out of the install folder (moved,
  not retired): the terminal client now opens `cfb_battler.db` in the app-data
  folder (`legacy_database_path` in `src/persistence/paths.py`), and the
  desktop never creates it. An old `data/cfb_battler.db` in the project folder
  is not migrated or used and can be deleted by hand.
- [ ] Steam Cloud: configure Steamworks Auto-Cloud for the app-data folder's
  `profile.json`, `run.json`, and `run.backup.json` on each OS, and decide on
  cloud-conflict UI. Multiple save slots are out of scope for now.
- [ ] Player-draft prospect skin tones are cosmetic UI picks, not saved; a run
  restored mid-draft re-rolls them for the current offer (drafted players keep
  their saved appearance).
- [ ] Drafted players keep the jersey colors chosen at draft time; a profile
  color edit while a run is saved recolors the UI theme on resume but not
  those saved appearances. Decide whether saved runs should follow the profile.
- [x] Give local AI opponents their own names and team colors: a 100-team
  catalog, a per-run draw of ten scheduled rivals and ten playoff reserves,
  rival colors on the match, result, bracket, and shop screens, and save
  format 4.
- [ ] AI team follow-ups: (done: with AI shopping each team is rebuilt from its
  own seed, so a playoff rematch is the same team with more weeks of shopping.)
  Decide whether a profile color edit mid-run should
  redraw clashing rivals (the draw only checks the color at run start), and
  whether the bracket should mark playoff rematches. Runs migrated from save
  format 3 get a fixed legacy draw, so their already-played games show that
  draw's rivals in the season tracker.
- [ ] Shop polish ideas: number-key shortcuts for shop cards, and a live-app
  pass on hover timing and keyboard flow (verified headless so far).
- [ ] Match screen polish ideas: on-card number-key hints, a play-log filter
  by drive or team, and an optional playback-speed setting.
- [x] Add the first named coach-upgrade catalog, run-unique purchase history,
  typed effects in match resolution/estimates, future-shop AP bonuses, and a
  one-time Bye Week purchase that skips a scheduled week without a match.
- [x] Make coach-upgrade effects fully inspectable in the shop and Depth Chart,
  preview live normal-play clock values, apply family yardage upgrades in the
  beneficial direction for positive and negative gains, and clarify conditional
  Field-Goal Lab probability.
- [ ] Expand the coach-upgrade catalog and tune its provisional costs and
  effect magnitudes through balance measurement and playtesting.
- [ ] Expand the play/scheme catalog toward 100+ named ideas without changing
  the six-family invariants.
- [ ] Design future player synergies and AP-saving actions. Unspent AP
  currently expires at the end of each shop visit.
- [x] Implement an eight-team, single-elimination playoff bracket after week
  10: seeding by regular-season losses, a shop before each round, tougher
  rivals each round, AI-vs-AI results, a bracket screen, CHAMPION and
  ELIMINATED endings, and save format 3.
- [ ] Tune playoff difficulty (Project plan step 23). Each round adds +0.25
  rival power; the old extra deck card per round is gone, since playoff rivals
  have now shopped for 10-12 weeks. With AI shopping, the Standard-shopping
  proxy wins about 88% / 66% / 41% of playoff games against Easy / Standard /
  Hard (`measure_football_balance.py --season`). Revisit after playtesting, and
  decide whether seeds should change rival strength.
- [ ] Decide whether playoff results should feed a career record, and whether
  the bracket should be viewable from the pause menu mid-shop.
- [ ] Revisit asynchronous opponents, accounts, and career history after the
  offline-first game loop is established.
- [ ] Audio: add a looping song for the intro (main menu) and shop, plus game
  sound effects. The Music and Sound effects volume sliders (Settings and the
  pause menu's AUDIO view) and `settings.json` are in place; playback should
  read `DesktopApplication.audio_settings` (or `music_gain` / `effects_gain`)
  and then drop the "Sound coming soon" note (`SOUND_NOTE` in
  `src/ui/profile_screen.py`).

## First-time player evaluation (2026-11-25)

A fresh playthrough of the desktop app plus 360 simulated runs (random,
"biggest number", and Hard-AI-logic players; shop choices were random). Goal:
one run should take 15-30 minutes, so defense stays light.

- [ ] Difficulty (Project plan step 23): a human playtester reached the
  playoffs on the first try while the old random-shopping sims rarely did, so
  sims understate real players. The current reference is the season-long
  Standard-shopping proxy (`measure_football_balance.py --season`): about 79% /
  66% / 51% wins per game against Easy / Standard / Hard. Don't retune from
  sims alone; consider a quick "try again" on the Fired screen.
- [x] Play calling often had one obvious answer: the rival's defense was visible
  before the call, every pass family misses about 29% of the time (so Deep
  Pass is the biggest number with no extra risk), runs average 3.7 yards
  against 6.0 for a countered Deep Pass, and cards show no risk. (Risk is now
  shown: a hand card's hover/focus tooltip gives the miss or fumble chance. The
  rival's defense call is now secret, and the play-family rebalance gave each
  family its own risks and big-play chances, so no call is always best.)
- [x] Defense is one call per drive followed by watching the AI drive replay
  (up to 9 plays); keep it light, but make the one call clear and informed.
  The strip now reads "PICK ONE DEFENSE FOR THIS DRIVE" with how long it lasts
  and a scouting line from the rival's whole deck.
- [x] No onboarding: no how-to-play or first-time hints. Unexplained terms
  include counters, "matched passes", "+20% QB", volatility, stamina, AP, Day,
  partner, and PAT. Added a How to Play page, five one-time tips, and "stops" /
  "stopped" / "defense call" wording in place of counters and matched passes.
  (Done: "PAT" is gone from player-facing text; the conversion prompt reads
  "KICK FOR 1, OR PLAY A CARD TO GO FOR 2" and the scoreboard "EXTRA POINT /
  2-PT".)
- [x] Draft: prospects at a position have identical stats, so the perkless
  Basic player is always the worst pick. Now each offer is three distinct
  types drawn with equal odds from the position's seven (Basic in any slot,
  about 3 offers in 7), every type has its own base stats with a seeded
  per-prospect spread (power ±2, volatility ±1 point, stamina ±3 points), and
  Basic (46 / 12% / 45%) is always the weakest overall, checked at import (see
  docs/player-perks-proposal.md §9; save format 5). No table value needed
  adjusting. Balance, `scripts/measure_football_balance.py --skip-plays`
  (300 games each, Team A Standard against the listed difficulty; both teams
  draft with the new rules; nothing else retuned):

  | Opponent | Team A win rate before → after | Points/game A; B before → after | Combined before → after |
  |---|---|---|---|
  | Easy | 0.623 → 0.707 | 19.86; 15.62 → 19.78; 13.87 | 35.48 → 33.65 |
  | Standard | 0.513 → 0.480 | 19.10; 19.08 → 17.97; 18.48 | 38.19 → 36.45 |
  | Hard | 0.350 → 0.277 | 17.34; 22.30 → 15.29; 22.35 | 39.64 → 37.64 |

  Scoring drops about 2 points a game (stronger specialists defend too), and
  the gap between difficulties widens: Easy concedes less to Team A and Hard
  wins more. Offense difficulty is Project plan step 4.
- [x] Cards switched from "YDS LIVE" to "BASE YDS" on two-point tries; they now
  keep the live estimate.
- [ ] Smaller UI issues: two of three coach pairs share a coach; temporary and
  permanent upgrades look alike apart from a small icon; result-screen bar colors mix
  run/pass and team colors; no halftime moment beyond the drive result box's
  HALFTIME. (Done: the "Hands & piles update after replay" notice is gone; a
  rival drive now ends in a drive chart and result box.)
- [ ] Visual polish: (done: the Settings/profile screen now uses the navy
  stadium style, with a helmet preview and a Help tips row; the main menu,
  fallback header, and window title say "Draft Drive Football"; the main
  menu's "FOCUS" tag is gone; card pictures were replaced by one text card
  face everywhere, 2026-12-05).
- [ ] Measure real run length against the 15-30 minute goal (Project plan
  step 23). A match now has about 64-72 offensive snaps between both teams
  (`--season`), so roughly 32-36 human calls, about 6 defensive calls, and
  the rival drive replays with their result boxes.

## Secret defense calls and the perk tray (2026-11-25)

- [x] The defense call is secret from the offense (see AGENTS.md): the field,
  strip, hand, tooltip, Play Log, replays, and perk callouts never reveal the
  AI's call; previews and AI offense use `calculate_blind_play_estimate` (a
  deck-weighted average over the defender's owned calls). Read Keys still shows
  its owner the rival's hand.
- [x] The perk tray shows every drafted specialist's perk (always-on ones with
  no status dot) in two rows, with a hover tooltip and a click/Enter rules popup.
- Balance, `scripts/measure_football_balance.py --skip-plays` (300 games each,
  Team A Standard against the listed difficulty; both AIs are blind on offense
  after the change; nothing retuned):

  | Opponent | Team A win rate before → after | Points/game A; B before → after | Combined before → after |
  |---|---|---|---|
  | Easy | 0.627 → 0.623 | 19.84; 15.80 → 19.86; 15.62 | 35.64 → 35.48 |
  | Standard | 0.500 → 0.513 | 19.07; 19.23 → 19.10; 19.08 | 38.30 → 38.19 |
  | Hard | 0.317 → 0.350 | 17.03; 22.73 → 17.34; 22.30 | 39.76 → 39.64 |

  Scoring is unchanged; Hard loses a little of its edge over Standard (its
  offense no longer sees the call). The script now takes about 2 minutes
  instead of 45 seconds because each AI offensive estimate averages over the
  defender's calls.
- [ ] Watch whether Hard still feels distinct now that its offense is blind;
  revisit only after human playtests.

## Planned features (2026-11-27)

- [x] Transfer player upgrades (Rare and Very Rare), built from the approved
  [docs/transfers-proposal.md](docs/transfers-proposal.md) (save format 8):
  Rare (4 AP) and Very Rare (6 AP) player-upgrade shop cards from the shop
  before week 4 through the championship shop, one entry per open position in
  the Rare / Very Rare pools; stats +10% / +20% over the position's best
  drafted specialist with the draft's spread rolled per offer; a YES/NO popup
  ("Are you sure you want to replace your QB - Mesh Reader?"); the old player
  leaves with every upgrade; one Transfer per position per run; Rare brings a
  specialist type with its perk, Very Rare one of eight new perks (Short
  Memory, Second Gear, Spectacular Grab, Push the Pile, Wrecking Ball, Film
  Study, House Call, Angle Tackle); visor, gold helmet trim, and a TRANSFER
  ribbon drawn in code. Measured with `scripts/measure_football_balance.py
  --skip-plays` (300 games each, Team A Standard; `--transfers` gives Team A
  Transfers at their base stats):

  | Team A gets | vs Easy | vs Standard | vs Hard | Points A; B vs Standard |
  |---|---|---|---|---|
  | nothing | 0.677 | 0.500 | 0.280 | 16.70; 15.72 |
  | Rare Transfers at QB, O-line, CB | 0.797 | 0.707 | 0.450 | 20.30; 14.17 |
  | Very Rare Transfers at QB, O-line, CB | 0.913 | 0.833 | 0.677 | 25.26; 11.85 |

  Very Rare perk fires per game (all eight on Team A, 600 games): Film Study
  1.00, Second Gear 0.99, Wrecking Ball 0.98, Angle Tackle 0.87, Spectacular
  Grab 0.37, Short Memory 0.35, House Call 0.30, Push the Pile 0.15. Snaps per
  game are unchanged (about 83).
- [ ] Transfer follow-ups: (AI rivals now sign Transfers in their simulated
  shopping; the old `transfers=` hook is retired.) Push the
  Pile is the weakest Very Rare perk with AI-style decks (try 5 yards if
  playtests find it invisible); Second Gear's 8 yards, Push the Pile's 4, and
  Angle Tackle's 10 are provisional; three Transfers swing a Standard game
  strongly, so revisit +10% / +20% in difficulty tuning (step 23).
- [x] AI shopping parity ([docs/ai-shopping-proposal.md](docs/ai-shopping-proposal.md),
  approved and built, save format 9): each rival is rebuilt at match start from
  its own seeded draft plus a simulated shopping history through the real shop
  (shops before weeks 1..N-1), with Easy / Standard / Hard shopping policies
  and offsets that ease in from -1.0 / -0.5 / -1.0 in week 1 to 0 / -1.5 / -2.5 by
  week 3 (`difficulty_power_offset`); today's extra deck cards by difficulty and round
  are gone; rivals play the Draw and Discard cards they buy.
- [ ] AI shopping follow-ups for difficulty tuning (step 23): the dials are the
  power offsets and their week-1 values and ramp (`football_ai.py`), the policy thresholds, horizons, Next Day
  caps, Easy's random-pick and stop chances, and `BONUS_CARD_VALUE_WEIGHT`
  (`football_ai_shop.py`); Easy never opens coach slots; snaps drop a few per game because rivals play bonus
  cards (10 s each); the measure is `measure_football_balance.py --season`.
  Do not ease difficulty from sims alone (a human playtester beat them).
- [x] Kick menu on any down: on downs 1-3 of the human's offense a KICK
  button on the outcome strip (or K) opens PUNT / KICK FG (live distance and
  make chance); a YES/NO popup ("Are you sure you want to Punt?" / "Are you
  sure you want to Kick FG?") confirms, and NO, Esc, or a click outside spends
  nothing. Decisions: field goals are offered from any distance (the chance may
  be 0%); the kick ends the drive and follows every fourth-down kick rule
  (odds, blocks, returns, clock, kickoff; a blocked kick the kickers recover
  goes over at the mirrored spot); Option / Spread and other fourth-down perks
  don't apply; events record `kick_down` (save format 6). The AI never punts
  early and kicks a 3rd-down field goal only with 20 seconds or less left in a
  half or overtime period, from 50 yards or shorter, unless three points would
  still leave it losing by more than 3 at the end of regulation. Field-goal
  odds past 67 yards (10%) now fall linearly to 0% at 77 yards and stay 0
  (before, every kick past 67 yards made 10%). Balance,
  `scripts/measure_football_balance.py --skip-plays` (300 games each, Team A
  Standard against the listed difficulty; nothing retuned):

  | Opponent | Team A win rate before → after | Points/game A; B before → after | Combined before → after |
  |---|---|---|---|
  | Easy | 0.707 → 0.703 | 19.78; 13.87 → 19.91; 14.00 | 33.65 → 33.91 |
  | Standard | 0.480 → 0.470 | 17.97; 18.48 → 18.07; 18.57 | 36.45 → 36.64 |
  | Hard | 0.277 → 0.290 | 15.29; 22.35 → 15.36; 22.37 | 37.64 → 37.73 |
- [x] Rebalance the offensive play families: three runs (Toss Run, Option,
  Inside Run) and three passes (Screen, Play-Action, Deep), with tackles for
  loss, breakaways, and a harsher stopped Option. Built from the approved
  [docs/play-rebalance-proposal.md](docs/play-rebalance-proposal.md) with every
  recommendation accepted (save format 7). Measured with
  `scripts/measure_football_balance.py --skip-plays` (300 games each, Team A
  Standard):

  | Opponent | Team A win rate before → after | Combined points before → after | Yards/snap before → after | 20+ / 40+ gains per game after |
  |---|---|---|---|---|
  | Easy | 0.703 → 0.677 | 33.91 → 31.13 | 6.03 → 5.62 | 2.30 / 0.67 |
  | Standard | 0.470 → 0.500 | 36.64 → 32.42 | 6.27 → 5.68 | 2.13 / 0.73 |
  | Hard | 0.290 → 0.280 | 37.73 → 33.65 | 6.44 → 5.87 | 2.34 / 0.73 |

  Points −10.2% and yards per snap −8.5% on average; today almost no play
  gained 20 yards and none 40. Perk fire rates stay in their bands (Downhill
  Fill 3.8 with Inside Run only; Deep Lock 1.4 with its new 8-yard cap).
- [ ] Follow-ups from the rebalance: Option / Spread is weakest at the Option
  family and Pro Style strongest at it while its perk rewards passes (proposal
  decision 8, revisit in difficulty tuning); offense and defense positions no
  longer mirror one-to-one (Toss Run, Screen, and Play-Action use their own
  defense pairs), so the coach cards' fixed position order no longer lines up
  partners for every family; the 12 new cards have text-only descriptions and
  reuse the pair tiles.

## Known bugs

- [x] The end-of-drive trim could discard the human's Challenge card right
  after a turnover or a failed kick, so the CHALLENGE THE LAST PLAY? prompt
  silently never appeared. When the human's drive ends on a challengeable play,
  the trim now keeps one Challenge card (2026-12-04; tests in
  tests/test_kick_challenge.py).
- [x] Opponent Discard (Rare) and Offensive Draw & Discard (Very Rare) resolved
  identically. Fixed by the independent-hand rules: every card replaces itself,
  and Draw bonus cards add one extra card, so Offensive Draw & Discard now also
  draws an extra offensive card while Opponent Discard only replaces itself.
- [x] After Remove One Card is used in a shop visit, a Next Day reroll could
  offer it again. It is now excluded from rerolled offers (and new slot
  unlocks) for the rest of that visit and returns at the next visit.
