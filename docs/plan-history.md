# Plan history

Finished plan steps and finished work items, with their measurements and decisions, moved
from [FUTURE_WORK.md](../FUTURE_WORK.md) on 2026-12-10. History only: the current rules are
in [docs/rules/](rules/), and file names here are the ones at the time (step 17 split many
files).

## Project plan, steps 1-17 (agreed 2026-11-27)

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
   [docs/strategy-proposal.md](strategy-proposal.md), decisions in §17-18,
   build order in §16). Built: bigger swings and the WHY line, rival habits
   (Hard's one silent mid-drive change), setups and the repeat penalty, tired
   players in four bars with one card face everywhere
   ([docs/card-energy-redesign-proposal.md](card-energy-redesign-proposal.md)),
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
11. [x] Shop layout and player popup (built 2026-12-06, commit c570ac0). Layout A of [docs/shop-layout-proposal.md](shop-layout-proposal.md),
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
    [docs/test-suite-report.md](test-suite-report.md).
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
    every difficulty, no random draws; rules in
    [rules/kicks.md](rules/kicks.md)). Week 6 of the second playtest had the rival trail 9-10 in range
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
17. [x] Big cleanup: remove unused code, speed up slow paths, and trim the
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
    - [x] Part C, the docs (2026-12-10; no code change). AGENTS.md became a short
      core with an index, its detailed rules moved to [docs/rules/](rules/), SYSTEM_MAP.md
      became one short entry per feature, and finished steps moved from
      FUTURE_WORK.md to this file. AGENTS.md 59 -> 10 KB, SYSTEM_MAP.md 59 -> 17 KB,
      FUTURE_WORK.md 52 -> 14 KB. A check that every old AGENTS.md statement, code name,
      and quoted phrase is in the new files passed.

## Plan step 25 (2026-12-24)

The new player perks, the new draft, and Transfers. Rules: [perks.md](rules/perks.md),
[match-screen.md](rules/match-screen.md), [defense.md](rules/defense.md). Measurements:
[player-perk-balance.md](player-perk-balance.md). Screenshots in a dark and a light team color:
`docs/mockups/balatro/step25/`.

* **Perks:** 10 for offense and 10 for defense, any perk at any position of its side, working only on
  plays or calls that player leads. The 56 named types, their perks, the transfer-only types, and
  the Basic players are gone, with the `PLAYER_PERKS_ON` pause.
* **Draft:** three choices with different perks, never one already drafted, no rerolls, equal
  stats for every position. The perk is read first, the stats second.
* **Transfers:** Rare has one perk and about +10% stats; Very Rare two perks and about +20%, named
  "Dual-Threat".
* **Cards:** a gold, gently waving title when the lead's perk affects the play now; the gold star
  and the row kept for a perk's name are gone. The hover box names the perk.
* **Secrecy:** every rival defense perk is hidden. Bruiser's drain and Pickpocket's "YOU DISCARD A
  CARD" are the two exceptions. A new picture test draws one snap under eight calls and leads.
  Read Keys and its panel are gone.
* **Rivals** draft and sign by the same rules. Moneybags counts a rival's real leftover AP; Bounty
  Hunter brings it a flat 1 AP a pretend game.
* **Saves:** format 19; older runs are set aside with a message, never deleted.
* **Checked:** 12 seeded seasons with a strong team (9 titles, 3 playoff losses), saved and reloaded
  416 times, matched uninterrupted ones exactly. They found one bug: a perk's amount could be saved as
  1 and come back as 1.0.
* **Speed:** the hand draws in 0.93 ms, from 1.00 ms: the players' energy is now worked out
  once a frame, not once a card.

## Plan step 32 (2026-12-27)

Every rival builds around its own two head coaches. Plans, tables, and method: [rival-plans.md](rival-plans.md).
No save format changed (23), and no item, price, or odds.

- **Plans:** 17 for the offense coaches and 18 for the defense coaches, at least two each, drawn on their own
  stream per team (`football_rival_plans.py`). Draft, shop, Transfers, removals, coach sales, and saved AP follow them
  (`football_ai_plan_values.py`): Hard best, Standard well, Easy loosely.
- **Teams, week 11, Hard:** Run Heavy runs 55 -> 74%, Pass Heavy 50 -> 28%; a Star Player's main leader leads
  36 -> 53% of the cards; Same Defense's favorite call is 34 -> 60% of its deck; Big Saver keeps 4 -> 13 AP. Easy
  leaves 55 -> 5 AP.
- **Playing:** Same Play and Star Player rivals set up their next snap; Big Hand rivals draw at once; Star Player
  rivals spend an energy card on a tired star. The defense call is still the same random draw.
- **Difficulty:** Easy's power -1 / +3.75 -> -16 / -8. The greedy stand-in wins 58 -> 76% on Easy, 52 -> 48% on
  Standard, 42 -> 41% on Hard (520 games each, give or take 4).
- **Leak fixed:** the yards on the human's cards were averaged over the rival's real defense deck, so a deck built to stop one play
  would have shown. They now ignore what the rival built (`calculate_preview_play_estimate`).
- **Speed:** the slowest week-13 build 178 -> 179 ms on Hard, 65 -> 127 ms on Easy; the slowest single shop visit (one
  idle frame) stays about 24 ms.

## Plan step 31B (2026-12-26)

One line for every coach, perk, card, and service, with its real number, the same on every screen. The
approved wording is [step31-wording-draft.md](step31-wording-draft.md); real-window screenshots are in
`docs/mockups/balatro/step31/build-b/`. No save format changed (23), and ids and code names are the same.

- **Words:** `football_effect_lines.py` is the only source and reads its numbers from the engine. The short,
  long, and "exact rules" versions are gone (`collection_text.py` too). Triggers are gold tags, gray in a
  match while the effect doesn't count on this play. How to Play has a second page, TRIGGER WORDS.
- **New names:** head coaches Same Defense (was Same Call) and New Defense (was Many Calls); cards Same Defense,
  New Defense, and Same Leader.
- **Rules changed:** Big Saver +1 yard for every 6 AP (was +½ for 3). Last Stand 3 yards inside the 30 (was 5
  inside the 20). Stubborn 2 yards (was 2½). Wild Card a flat +2 on a new play. Bounty Hunter no longer pays
  for 4th-down stops. Two-Minute Drill and Front Seven Film +3 power (was +5%). Vertical Threat +1 yard on deep
  passes. Ground Game +1 on a repeated run. Air Show +2 after a caught pass, across runs and drives. Run Blitz
  +2% fumbles, Pass Rush +4% sacks (both were Big Play). Bend Don't Break 1 yard a first down, no limit. Card
  Counter, Empty Hands, Film Loop, Disguise a flat 1 yard. Red Zone no longer costs Big Play elsewhere. New
  Defense card 2 yards (was 1½). Grows never resets. Tires 1 extra energy (was ½).
- **Wording fixes after the build:** the 1ST 3 SNAPS defense says "RIVAL DRIVE: +3 power for 3 plays" (it said START
  OF DRIVE, which means your ball). A defense's hover box says "Stops Deep Pass. Slows Short Pass." (was "Big stop
  on…"). A rival's Last Line says "YOUR PLAY: Inside their 30, -3 yards" (it said GOAL LINE, which means your own
  goal line). `test_no_trigger_names_the_wrong_teams_ball` guards the triggers.
- **Rarity (price):** to Common: Vertical Threat, Open Field, Bombs Away (3). Common to Uncommon: Ground Game, Air
  Show (3). Rare to Uncommon: Next Man Up, Deep Rotation, Heavy Legs (4 to 3), DRAWS cards (2). Uncommon to Rare: Keep
  the Chains, Halftime Adjustments, Card Counter, Empty Hands, Film Loop, Disguise, Star Treatment (3 to 4).
  Assistant coaches unlocked by week 1 / 3 / 5 / 7: 11 / 23 / 36 / 37 (was 10 / 27 / 36 / 37). A given play or
  call is about 8% rarer in weeks 3-4 (item weight 0.875 to 0.808), since the DRAWS cards share their part.
- **Balance**, win-rate points a coach or card adds, before -> after (1200 games a row, ±4.0;
  `measure_shop_builds.py`, `measure_head_coaches.py`, `measure_player_perks.py`):

  | Item | Before | After | Item | Before | After |
  |---|---|---|---|---|---|
  | Two-Minute Drill | +3.5 | +4.3 | Film Loop | +7.0 | +7.1 |
  | Front Seven Film | +3.2 | +3.4 | Disguise | +8.6 | +8.0 |
  | Vertical Threat | +2.7 | +4.7 | Red Zone card | -1.8 | +0.2 |
  | Ground Game (run deck) | +6.2 | +2.6 | Grows card | +5.6 | +7.4 |
  | Ground Game (one-play deck) | +1.5 | +2.5 | New Defense card | +7.7 | +10.2 |
  | Air Show | +6.3 | +5.8 | Tires card | -0.7 | +1.6 |
  | Run Blitz | +6.3 | +7.5 | Last Stand | +3.8 | +3.1 |
  | Pass Rush | +5.6 | +5.3 | Stubborn | +9.1 | +6.5 |
  | Bend Don't Break | +5.2 | +12.6 | Wild Card | +8.3 | +5.9 |
  | Card Counter | +7.6 | +6.8 | Big Saver, 12 AP | +14.8 | +14.8 |
  | Empty Hands | +2.9 | +8.9 | Big Saver, 5 AP | +3.9 | +0.0 |

  Nothing was retuned. For step 33: Bend Don't Break looks too strong, Red Zone and Tires close to useless, and
  Big Saver gives nothing under 6 AP.
- **Drawing time** (CPU a frame), before -> after: shop 2.23 -> 2.30 ms, shop hover 2.24 -> 2.30 ms, match
  1.86 -> 1.96 ms; the first shop 90 -> 74 ms.

## Plan step 31A (2026-12-25)

Which defense stops which play, at a glance. Presentation only: no rule, number, random stream, or
save format changed. The approved look is in `docs/mockups/balatro/step31/`; screenshots of the
finished game are in its `build-a/`.

- One symbol per play (hammer, lightning bolt, target, rocket) replaced the arrow on every card, and a
  defense shows it in a white shield. The position tag is at the top right on every card.
- "STOPS INSIDE RUN" became "INSIDE RUN DEFENSE" everywhere; ids and code names are unchanged. A
  defense's foot is a green box (the play it beats) and a red one (the two that beat it), read from the
  engine's own rule.
- After a rival play its symbol stands beside the human's shield. The human's own plays show nothing.
- The strip says only PICK A DEFENSE. The "It stays until..." line and the SCOUTING line are gone.
- Player upgrades show NEXT GAME (gold hourglass) or WHOLE RUN (blue up arrow) in all five places.
- The back of Bulldozer's head is round (`square_back` in `scripts/arcade_heads.py`): only his six
  pictures changed.
- Drawing time (CPU), before -> after: shop 2.25 -> 2.27 ms, match on defense 1.65 -> 1.68 ms, match on
  offense 1.75 -> 1.78 ms; the first time each is drawn, 75 -> 79, 72 -> 82, and 91 -> 100 ms.

## Plan step 30, the arcade look (2026-12-25)

Every player picture was redrawn in the look approved in `docs/art-sources/arcade-look/`: smooth
bodies, real necks, linemen with their heads low, and smooth helmets. Presentation only.

* `scripts/process_perk_heads.py` now draws every picture ahead of time, 220 files (5.4 MB) in
  `src/ui/assets/players/`. The game adds only the team's colors.
* Cleaned up on the way: dark dots on jerseys and the D-line's forearm, green edges on Iron Man's bun and
  Last Stand, and skin under Last Stand's beard.
* Drawn by the game in the approved colors, all 80 players differ from the approved sheets by 0.3 of 255 on average.
* Heads stand a little taller than before, so bodies on some small cards are up to 12% smaller.
* Processor time, before and after: first draft screen 48 and 37 ms, first shop 99 and 89 ms, then per
  frame: draft 1.4 and 1.3 ms, shop 2.3 and 2.3 ms, match 1.9 and 1.9 ms.
* Comparison sheets and real-window screenshots: `docs/mockups/balatro/step30/arcade-build/`.

## Plan step 30 (2026-12-25)

Drafted players lost their helmets: each of the 20 perks has its own head, made by the user, on
all of its side's bodies. Presentation only: no rule, number, or save format changed.

* `scripts/process_perk_heads.py` cuts out the originals, sizes every face alike, turns the magenta
  cloth into a team-color mask, takes the helmets off the eight bodies and the stiff-arm pose, and
  makes the Transfer helmets.
* Transfers alone wear helmets (Rare silver stripe, Very Rare gold stripe and star); the visor and
  gold rim are gone. Rival defenders all wear one plain helmet. The champion screen gained a row of
  the eight players' heads.
* Bodies are 10-15% smaller in most pictures, to leave room for the tallest hair at one size for all.
* Processor time, before and after: first draft screen 21 and 45 ms, first shop 55 and 99 ms, then per
  frame: draft 2.4 and 1.4 ms, shop 2.5 and 2.3 ms, match 1.9 and 1.9 ms.
* Sheets and real-window screenshots: `docs/mockups/balatro/step30/`.

## Plan step 29, second part (2026-12-24)

A shop you can build a strategy from: 17 more assistant coaches (38 in all), 8 more special versions (19 in all),
and TEAM's first slot always offers an assistant coach. Nothing was removed. Rules: [shop.md](rules/shop.md#strategy-coaches-plan-step-29),
[plays.md](rules/plays.md#special-plays-plan-step-22d), [defense.md](rules/defense.md#more-special-calls-plan-step-22e).
Measurements: [shop-build-balance.md](shop-build-balance.md). Screenshots from a real macOS window in a dark and a
light team color: `docs/mockups/balatro/step29b/`.

* **The coaches** each reward one way to play, and hold back in a deck that doesn't suit them. The versions
  come on every play or call with every lead.
* **Changed after measuring:** coaches that add up over a drive or a game (Ground Game, Card Counter, Film Loop,
  Disguise, Empty Hands, Bend Don't Break) were about twice too strong at 1 yard a step and give about half that; Open Field and Bombs
  Away went from 4% to 15% Big Play, Takeaway Spark from 2 to 5 yards, Heavy Legs from 2 to 5; COPIES counts every
  four cards, not two; NEW CALL takes 1½ yards, not 2.
* **The shop:** the plays and calls keep the share of PLAYBOOK they had, split between more versions.
* **Layout:** three were compared in a real window. Used: the TEAM and PLAYBOOK titles stand beside their notes at
  the right, which leaves the left to the ASSISTANT COACH tab.
* **The Collection** has two pages in PLAYS and in COACHES, with buttons that work by mouse and keyboard.
* **Secret:** a rival's Film Loop, Disguise, and its four new calls. Turning them on or off changes no pixel.
* **The computer** first leaned on runs because it had Open Field, which taught the rival to stop them and lost
  games. It no longer leans for a bonus that never changes.
* **Saves:** format 23. A shop saved open keeps its offers; the coach slot starts with the next ones.

## Plan step 29, first part (2026-12-24)

Big Play % replaces volatility, and every drafted player trades one stat for another. Rules:
[plays.md](rules/plays.md#the-numbers), [perks.md](rules/perks.md#drafting), [shop.md](rules/shop.md),
[defense.md](rules/defense.md). Measurements: [big-play-balance.md](big-play-balance.md). Screenshots
from a real macOS window in a dark and a light team color: `docs/mockups/balatro/step29/`.

* **The stat:** 6% is average and plays exactly as before: 40 seeded games, 3,768 events, came out
  identical. Offense: the chance to break a long gain. Defense: more losses and sacks, a few more takeaways.
* **The draft:** three choices that each lean another way, random whatever the perk or position, worth
  the same in all. Green and red arrows mark the strong and weak stats. Transfers trade the same way.
* **Changed after measuring:** a defender's Big Play was cut to under half its first strength (4% won
  60%); offensive Big Play upgrades give about 1.5 times a defender's; stamina trades at a better rate;
  RED ZONE went from +15 / −2 points to +20 / −1.
* **What touched volatility:** player stats, both leads' part of the gain's variation, the upgrades,
  Transfers, RED ZONE cards, and the rivals' shopping. No perk, head coach, or assistant coach did.
* **Rivals** value all three stats at the measured rates. Fixed on the way: their draft would never have
  taken an Iron Man, by counting his stamina as nothing.
* **Saves:** format 22; format 20 and 21 runs carry on, each player's Big Play worked out from their volatility.
* **Checked:** 24 seeded seasons with a strong team (8 on each difficulty; 16 titles), saved and reloaded 426
  times, 387 of them during a game, matched uninterrupted ones exactly.

## Plan step 28 (2026-12-24)

Twelve more head coaches (16 in all), three offered a side each run, and the rival's coaches on screen.
Rules: [shop.md](rules/shop.md#head-coaches), [match-screen.md](rules/match-screen.md#the-rivals-coaches),
[defense.md](rules/defense.md), [ai.md](rules/ai.md). Measurements:
[head-coach-balance.md](head-coach-balance.md). Screenshots from a real macOS window in a dark and a light
team color: `docs/mockups/balatro/step28/`.

* **Offer:** three different coaches a side from the run's seed, on a stream of its own, saved; no rerolls.
* **Rivals** pick from all eight a side, lean toward the plays and calls their coaches reward, and go for
  it more often with 4th Down. So an older run's later rivals can have other coaches than before.
* **On screen:** the rival's coaches are named in the shop's NEXT OPPONENT box and on the scoreboard, where
  the rival's hand counts moved down to make room. Same Call and Many Calls show only as SECRET.
* **Changed after measuring:** Same Play 3 to 4 yards, Star Player 3 to 5, Big Saver 1 yard a step (cap 4)
  to a half (cap 2), Run Wall 2 to 1, Many Calls 2 to 1, Wear Down half a bar to a whole one.
* **Pictures:** seven new portraits; the originals are in `docs/art-sources/head-coaches/`. Five of the older
  unused ones (now Pass Heavy, Same Play, Run Wall, Pass Wall, Many Calls) lost stray pink and green edges.
* **Collection:** 16 head coaches in two rows of eight; shop coach tiles are a little smaller.
* **Saves:** format 21; format 20 runs carry on.
* **Checked:** 24 seeded seasons with a strong team (all 16 coaches on both sides, every difficulty; 9
  titles), saved and reloaded 612 times, 588 of them during a game, matched uninterrupted ones exactly.

## Plan step 26 (2026-12-24)

The first four head coaches. Rules: [shop.md](rules/shop.md#head-coaches),
[screens.md](rules/screens.md#coach-pick-and-player-draft), [defense.md](rules/defense.md).
Measurements: [head-coach-balance.md](head-coach-balance.md). The approved picture and screenshots in
a dark and a light team color: `docs/mockups/balatro/step26/`.

* **Coaches:** Run Heavy, Many Plays, Takeaways, and Same Call replace all ten old ones, whoever leads
  the card. Every position and power bonus, both Balanced coaches, the old perk code, and
  `HEAD_COACH_PERKS_ON` are gone. The unused portraits stay for step 28.
* **Staff screen:** all coaches at once, one picked a side, then HIRE STAFF. Three a side fit too.
* **In a game:** the coach is in the hover box, On or Off for this play, and never turns a title gold.
  No badge or Play Log line says a coach worked, for either team.
* **Secrecy:** no screen names a rival's coach, and no estimate counts their Same Call. A picture test
  draws one snap with it off and on.
* **Changed after measuring:** Takeaways from 3 points to 1 (3 won 69.5%). Same Call was tried at 3 yards and put
  back to 2: at 3, decks built for it gained 15 to 19 points of win rate.
* **Rivals** get one random coach a side from their own seeded stream.
* **Saves:** format 20; older runs are set aside with a message, never deleted.
* **Checked:** 16 seeded seasons with a strong team (14 titles, 2 playoff losses), saved and reloaded
  628 times, 617 of them during a game, matched uninterrupted ones exactly.

## Plan step 24C (2026-12-23)

The finished card look; drawing only, no rule, number, or save change. Rules:
[match-screen.md](rules/match-screen.md#card-faces-one-look-everywhere-football_card_facespy).
Mockups and screenshots in three team color pairs: `docs/mockups/balatro/step24c/`.

* **Cards:** the whole lead on a dark shade of the title's color, in front of one thick arrow for
  each play; a white bar stops the arrow on a defense call. Position on a gold tag. The X's and
  O's drawings, their colors, and their tests are gone (the older mockup scripts that borrowed
  them no longer run).
* **Unlike the mockup:** the player is smaller on narrow cards, so the arrow's tip and turn always
  show; the arrow is placed from each player's real outline; the tag sits in the corner.
* **Tired leads:** gray player and orange tag. **Yards plate:** the lead's face and position before the
  result, for both teams.
* **Collection:** a tile shows one lead; the details show all four, with the football names.
* CHALLENGE's "AFTER YOUR NEXT PLAY" was cut off on narrow cards; it now has up to four lines.
* **Speed:** typical frames take the same time as before (hand 1.9 ms, shop 2.4 ms). The first frame of
  the Playbook and Collection takes about 11 ms longer, once, while the pictures are made.

### Follow-up: black boxes and dark edges (2026-12-23)

Drawing only. Rules: [screens.md](rules/screens.md#player-pictures). Before and after pictures:
`docs/mockups/balatro/step24c-fix/`; the `step24c/` screenshots were retaken in a real macOS window.

* **Black box around players on macOS:** the card picture was made in the display's format, whose
  alpha channel turns see-through pixels black. The step's screenshots used the dummy driver,
  which has no such channel. Every solid picture now comes from `opaque_surface`, moved to
  `src/ui/surfaces.py`: card scenes, arrows, turf, end zones, perk tags, menu art, the curtain.
* **Dark, rough edges:** player art and heads are shrunk with their colors weighted by alpha. The halo
  is gone: with clean edges, none looked better than a soft one on both bright arrows.
* **Speed:** typical frames take the same time; the Playbook and Collection take 2 to 3 ms longer the
  first time they open.

## Plan step 24B (2026-12-23)

New pictures for three positions; no rule, stat, or layout change. Rules:
[screens.md](rules/screens.md#player-pictures). Sources and screenshots:
`docs/mockups/balatro/step24b/`.

* **Pictures:** D-line, linebacker, and cornerback have their own. Safeties keep the defensive
  back picture. All four defenders, and their highlighted pose, face left on both teams.
* **From the sources:** 1024x1024 drawings of 100x100 art pixels, so each art pixel is read from
  the middle of its square and snapped to the older pictures' colors. The D-line was drawn about a
  tenth bigger and too wide for the sprite: 10 near-copy columns and 5 rows were taken out (never
  resized), its grass narrowed, and green behind its face mask filled in. The linebacker's grass
  lost 3 rows.
* **Saves:** format 18 renames the pictures of a saved D-line and cornerbacks. Two real format 17
  runs (shop and mid-match) played on to the run's end exactly as in the build before.
* A Transfer card's position tag moved to the other top corner for defenders, off the face.
* Drawing takes the same time as before.

## Plan step 24A (2026-12-23)

The redesign's four plays are in the game (rules only; the finished card look is 24C). Rules:
[plays.md](rules/plays.md) and [defense.md](rules/defense.md). Screenshots:
`docs/mockups/balatro/step24a/`.

* **Plays and calls:** 16 play cards (Inside Run, Outside Run, Short Pass, Deep Pass × QB, RB, WR,
  O-line) and 16 call cards, 8-card starting decks, readable ids, only the lead counts, one roll
  a snap, and three results (big stop STOPPED, small stop SLOWED, open). Setups and the repeat
  penalty are gone. The effects work on any play or call with any lead.
* **Fair in the real engine** after three small number changes, all within 0.4 yards of step 23:
  [four-play-fairness.md](four-play-fairness.md#in-the-real-game-plan-step-24a).
* **Rivals** call a defense by a weighted random draw (25 / 50 / 75% toward recent plays) and never
  take the best guess every time. Their shop spending values were scaled by 0.6, because one
  lead's upgrade is worth about 0.6 of what a pair's was; without it Hard hoarded AP.
* **Paused** by `football_pauses.py`: player perks (step 25), head coach perks (step 26, with +10%
  and no penalties meanwhile), and Small Playbook (always on with 8-card decks). Multiple Looks
  now tops out at +4, since there are four plays.
* **Shop:** one item per play and version, the lead picked after. Play and call items weigh 1.5, so
  each group keeps its share (20,000 draws a cell; exactly equal by calculation):

  | PLAYBOOK offers | Week 1 | Week 3 | Week 5 | Week 13 |
  |---|---|---|---|---|
  | Plain plays and calls, before → after | 92.3 → 92.3% | 23.9 → 24.5% | 14.6 → 14.4% | 13.1 → 12.8% |
  | Special plays and calls | 0 → 0% | 60.1 → 59.5% | 72.1 → 72.1% | 69.6 → 70.1% |
  | Bonus cards | 0 → 0% | 6.2 → 6.3% | 5.9 → 6.2% | 9.7 → 9.5% |
  | Services | 7.7 → 7.7% | 1.8 → 1.8% | 2.6 → 2.5% | 3.2 → 3.4% |
  | Payday cards | 0 → 0% | 8.1 → 7.9% | 4.9 → 4.7% | 4.3 → 4.2% |

* **Saves:** format 17. Older runs are moved aside, never converted, and explained once. The old
  migration steps and their 12 test saves were removed.
* **Season win rates** of the two stand-in players, 200 runs a difficulty, not retuned (step 33):

  | Player's win rate, before → after | Easy | Standard | Hard |
  |---|---|---|---|
  | Standard stand-in, all 13 weeks | 74.5 → 54.9% | 59.8 → 50.9% | 38.7 → 43.0% |
  | Standard stand-in, weeks 1-3 | 65.0 → 52.2% | 56.3 → 51.5% | 45.2 → 51.0% |
  | Standard stand-in, weeks 11-13 | 84.3 → 62.7% | 60.7 → 50.0% | 30.8 → 34.0% |
  | Greedy stand-in, all 13 weeks | 72.9 → 53.6% | 59.9 → 52.3% | 41.2 → 41.2% |

  **Easy is no longer clearly easier than Standard** (about 54% against 51%), so step 33 must
  retune it. One-play decks win only 31-38% against Hard, partly from its mid-drive change
  ([details](four-play-fairness.md#against-rivals-that-learn)).

* Fixed on the way: opening a deck pile kept the focus and highlight of a hand card.

## Plan step 23 (2026-12-23)

A simulation outside the game (`scripts/prototype_four_plays.py`) of the redesign's four plays,
single leads, and three stop results. Nothing in the game changed. Report:
[four-play-fairness.md](four-play-fairness.md).

* Goal met on two seeds not used for tuning (36,000 games a deck): every deck in groups 1-4 wins
  47.5-51.8% against the balanced deck and an even defense.
* The first settings were far off (Only Inside Run 76%, All risky plays 38%). Two causes: a steady
  play is worth more than a wild one with the same average, and a one-play deck gains from drives
  where the one call misses it completely. Fixed with about 1.5 more yards on risky plays and a
  scoring level near today's (16-17 points).
* Reported, not tuned: one-play decks win 46-49% against a light learner and 34-38% against a
  strong one; star decks win 6%.

## Plan step 22N (2026-12-23)

- [x] The Collection, a full-screen, read-only reference with five tabs, from the approved
  layout A (`docs/mockups/balatro/collection-a-*.png`). Screenshots are in
  `docs/mockups/balatro/step22n/`.
  - It opens from COLLECTION in the pause menu (after PLAY LOG in a match, else after KEEP
    PLAYING) and from a full-width button under HOW TO PLAY on the home screen; save and
    profile messages moved under YOUR PROGRAM to make room.
  - 134 entries stand for every item in the catalogs: 23 plays, defense calls, and
    special versions; 17 bonus and shop cards; 56 players; 31 coaches; 7 upgrades.
  - Differences from the mockup: player tiles are larger faces, four to a row, one
    position at a time; special versions carry a small sword (plays) or shield (defense
    calls), since two share the name 3RD & 4TH DOWN.
  - Drafted players have no rarity in the game, so their tiles have a plain border.
  - Every entry has a plain sentence in `collection_text.py`; five special versions
    show the game's own text, which was already plain.

## Plan step 22M (2026-12-23)

Match popups: the result plate, the TOUCHDOWN! banner, perk badges in the box under the field,
and a pause for replays. Display only. Screenshots in [step22m/](mockups/balatro/step22m/);
rules in [match-screen.md](rules/match-screen.md).

* Changes from [popups-22m.html](mockups/balatro/popups-22m.html): the banner's letters land
  within 0.4 s; the down's tag moves up when the replay's buttons would cover it; HALFTIME
  and other period banners sit lower, clear of the plate; a badge's rules open under the box;
  a sack is only a loss, except the human's own Stunt Sack; the replay's buttons say
  PAUSE [P] and PLAY [P], so they can't be taken for PAUSE [ESC].
* The TURNOVER and BLOCKED tags and the strip's callout pill are gone.
* Second round, after the user's first test: no total in the replay label (plays numbered from
  the drive's start); badges kept between a drive's plays with a "PLAY 3" tag; the 2:00 warning
  waits until the plate or banner is open; a half-ending kickoff names its real kicker; the
  plate keeps off the drive chart's old rows, and YOUR DEFENSE off the down marker. Two more
  things gave the drive's length away and were fixed: the Depth Chart's energy during a
  replay, and the whole drive's chart behind a 2:00 warning.
* Third round, after the user's second test: the kept badges and their "PLAY 3" tags are gone,
  because a badge that stayed until the next perk made it look active on every play. Instead a
  play that shows a perk lasts 2 seconds in a replay, and its plate (or a tag under the
  TOUCHDOWN! banner) names the perk closest to the result. In simulated seasons a rival drive
  averages 6.5 plays, 4 with a shown perk, so its replay runs about 4 seconds longer
  (median 3).
* Fourth round, the user's choices: power bonuses (three of every four plays with a perk showed
  nothing else) keep their badges but get no extra second and no plate line, so a drive's
  replay runs about 1 second longer, not 4; and a replayed touchdown's banner stays wide open
  until its play ends, instead of starting to close 0.1 s before.
* Played in real windows at 1280x720 (navy and gold) and 1440x776 (gold and silver). Every
  sampled partial frame (one in seven) matched a whole redraw pixel for pixel.

## Plan step 22L (2026-12-23)

Movement: the ball over the SHOP sign, the card ripple and lift, the shop's opening, and
titles that flip in. Visual only: no change to rules, random streams, the save, or the
playtest log. Screenshots in [step22l/](mockups/balatro/step22l/); rules in
[screens.md](rules/screens.md#movement).

* Changes from [motion-22l.html](mockups/balatro/motion-22l.html): the ball's arc covers its
  whole path and it leaves behind the season box, not over it; the first ripple comes 3 s
  after the cards appear; the coach pairs, draft candidates, and match hand ripple 4 pixels,
  the shop 6; before week 1 the marker comes in from the season box's edge.
* A movement's frame redraws, scales, and shows only its own area (`begin_motion`,
  `SharpScaler`). In real windows (1280x720 to 1440x777, dark and light team colors) all 336
  such frames matched a whole redraw pixel for pixel.
* CPU of one core, idle, in a real window (Apple M1, averaged over 24 s, before -> after):

  | Screen | 1280x720 | Largest window here (1440x777) |
  |---|---|---|
  | Shop | 1.3% -> 6.7% | 1.3% -> 9.1% |
  | Match | 1.2% -> 2.6% | 1.2% -> 2.9% |

  Scaling the shop to 1920x1080 costs 9.3%. A part is scaled on one thread: several threads
  finish it sooner but use twice the CPU time (the shop was at 12.6%). Scaling only the part's
  own columns and rows would be cheaper still, but `smoothscale` then rounds differently.

## Plan step 22K (2026-12-22)

The TEAM and PLAYBOOK shop, 21 coaches in five spots, selling, Sponsors, Payday cards, and
Bye Week as a one-time card. Save format 16. Screenshots in
[step22k/](mockups/balatro/step22k/). Nothing was retuned.

* Season stand-in (`measure_football_balance.py --season`, 40 runs, 520 games a row; it shops
  like Standard, never values Win Streak, and never sees a Bye Week). A row's win rate is good
  to about 4 points, so none of these changes is clearly real:

  | Rival | Win rate before → after | Points for; against | Yards a snap, rival |
  |---|---|---|---|
  | Easy | 0.790 → 0.763 | 20.4; 9.5 → 19.9; 11.6 | 5.64 → 6.01 |
  | Standard | 0.612 → 0.617 | 18.2; 15.5 → 19.1; 16.0 | 6.62 → 6.91 |
  | Hard | 0.388 → 0.379 | 14.3; 17.7 → 14.7; 19.2 | 7.14 → 7.47 |

* AP on hand as a shop opens, and what a team has bought after 12 shops (60 teams a row):

  | Shopper | AP at weeks 2 / 5 / 8 / 12 | Coaches owned | Sold | Sponsors | Paydays |
  |---|---|---|---|---|---|
  | Easy | 17.6 / 33.5 / 49.0 / 68.6 → 18.3 / 32.9 / 46.2 / 65.2 | 0 → 2.8 | 0 | 0.10 | 0.13 |
  | Standard | 13.1 / 12.4 / 13.3 / 13.8 → 12.3 / 12.8 / 12.8 / 13.2 | 9.8 → 4.3 | 0.52 | 0.13 | 0.23 |
  | Hard | 12.4 / 13.1 / 13.5 / 14.2 → 12.3 / 14.1 / 13.7 / 13.4 | 11.2 → 5.0 | 1.83 | 0.15 | 0.93 |

  Easy never unlocks slots, so it owned no coaches while their section started locked.
* A Standard shopper made to buy every Sponsor it can afford gets 0.26 by week 13 (2 at most,
  250 runs) and does no better than the plain one (-0.3 points, +-1.1).
* One coach added to one side of a mirror match (400 games each, +-1.1 points): Coach of the
  Year at +8 power +12.9 points (86% wins); War Chest or Win Streak at +5 +7.8 (76%);
  Multiple Looks +5.1; Small Playbook +3.6; Deep Rotation +3.5; Front Seven Film +2.7;
  Two-Minute Drill +2.0; Keep the Chains +1.9; Balanced Attack +0.9; Vertical Threat +0.3;
  Special Teams Coach +0.2. The three yard coaches together +7.3; with 13 flat power too,
  +27.3 (99%).
* Building a week-13 rival (CPU ms, median / worst of 14): Easy 25 / 35 → 29 / 39, Standard
  62 / 77 → 46 / 53, Hard 78 / 89 → 77 / 90.

## Plan step 22I (2026-12-22)

Unspent AP carries over, Next Day costs 1, 2, 3, ... AP a shop, and Hard saves on purpose.
Nothing new is saved (still format 15): the price comes from the day.

* The rivals' `wasted_ap` became `saved_ap`, the AP left at the end of each shop.
* Hard's price for its AP (`HARD_SAVE_VALUE`) was tuned head to head against a Hard that
  only carries leftovers: same drafts and shop streams, weeks 2-13, both sides of every
  match. Sweep on 60 seasons a row (win rate, about +-1.6 points standard error):

  | Yards per AP it saves for | Wins | Points a game | Weeks 2-4 |
  |---|---|---|---|
  | 4 every week | 53.1% | +0.5 | 50.6% |
  | 8 every week | 59.2% | +3.0 | 44.7% |
  | 12 every week | 61.2% | +3.2 | 48.6% |
  | 10 before each rarity unlock only | 51.9% | +0.7 | 49.7% |
  | 5 / 6 / 10 in weeks 1-3 only | 54.8% | +1.1 | 50.3% |
  | 8 in weeks 4-11 | 56.7% | +1.6 | 50.0% |
  | **10 in weeks 3-9, 8, 6 (shipped)** | 60.3% | +2.9 | 50.8% |

  Shipped table again on 120 fresh seasons: **59.7% +-1.2, +2.8 points a game**. It carries
  only 1-3 AP a shop, so much of the gain is from passing on weak offers and rerolling.
* Balance, `measure_football_balance.py --season --proxy greedy --runs 200` (2,600 games a
  row, same seeds before and after; the stand-in shops like Standard and carries AP too).
  Nothing was retuned:

  | Rival | Greedy stand-in wins | Weeks 1-3 | 4-6 | 7-10 | 11-13 |
  |---|---|---|---|---|---|
  | Easy | 0.767 → 0.774 | 0.595 → 0.613 | 0.655 → 0.650 | 0.855 → 0.859 | 0.932 → 0.947 |
  | Standard | 0.560 → 0.584 | 0.527 → 0.533 | 0.557 → 0.585 | 0.586 → 0.610 | 0.563 → 0.600 |
  | Hard | 0.475 → 0.397 | 0.418 → 0.417 | 0.475 → 0.438 | 0.537 → 0.399 | 0.447 → 0.335 |
  | Hard, carry-only | 0.480 | 0.417 | 0.482 | 0.527 | 0.480 |

* AP carried out of the shops before weeks 1-12 (mean of 20 rivals): Easy 5.5 rising
  steadily to 61.8, Standard 0.2-1.3, Hard 0.5-2.5 (most after week 3).
* Building a week-13 rival (median ms): Easy 27 → 31, Standard 63 → 73, Hard 74 → 91.

## Main menu stadium and the cut-off tip prompt (2026-12-22)

After step 22J, from the approved `menu-c-endzone.png` in
[docs/mockups/balatro/](mockups/balatro/). No rule or save change.

* The menu's turf became an end zone scene with a slightly moving crowd and ribbons. Menu
  draw 0.85 -> 0.48 ms (median). Sitting idle for 10 s in a real window: 0 -> 40 frames,
  1.3% -> 4.4% of one core. It was 8.2% at 5 steps a second with a settle frame after
  each, so `frame_clock.wake_at` gained `settle=False`.
* A one-time tip on the outcome strip covered the start of the prompt: its width was
  figured from a smaller font than the prompt's. The strip now places the tip itself.

## Plan step 22J (2026-12-22)

The new look and card art on every screen. A visual change only: no rule, price, random
stream, or save change (still format 15). The mockups in
[docs/mockups/balatro/](mockups/balatro/) were the contract; screenshots of the result are in
[step22j/](mockups/balatro/step22j/).

* Button roles live in `style.BUTTON_ROLES`. Buttons the plan didn't name got the closest
  role: Yes, OK, and the coin toss are green; kicks, Challenge, filters, and toggles blue;
  difficulty buttons, No, Decline, and Skip gray; Start New Run (it replaces a saved run)
  and the Playbook's Remove red; the Playbook's Upgrade orange.
* Players take the profile's colors when drawn, so old saves need nothing.
* Expected yards left the hand card; the hover box has the same blind estimate.
* Draw time, one core, best / median ms, same scenes before and after: shop 3.12 / 3.25 ->
  2.55 / 2.63, match 1.85 / 1.89 -> 1.83 / 1.86. Rounded boxes are cached as plain
  rectangles; without that the match took 2.45.

## Plan step 22H (2026-12-22)

One card per play type: 12 plain cards, 66 special versions of them named for their family
(the effect is the tag), Grows counted per copy, ¼ bar for every defense call, one
per-item rarity weight table for all shop odds, save format 15.

* Copy choice when only an action is named: the copy worth the most yards, then No-Tire,
  then hand order.
* Real odds, 6,000 seeded shops with everything unlocked (24,000 Plays & Schemes slots):
  plain 13.2%, special 73.4%, bonus and energy 10.0%, services 3.5%. Transfers were 7.4% of
  Player Upgrades slots.
* Balance, `scripts/measure_football_balance.py`, same seeds before and after; nothing was
  retuned. `--skip-plays --games 300` (Team A Standard):

  | Opponent | Team A win rate | Points/game A; B | Yards/snap |
  |---|---|---|---|
  | Easy | 0.463 → 0.473 | 14.91; 15.58 → 15.09; 15.23 | 6.28 → 6.42 |
  | Standard | 0.533 → 0.477 | 17.06; 16.52 → 16.43; 17.14 | 6.64 → 6.79 |
  | Hard | 0.377 → 0.380 | 12.85; 17.02 → 12.94; 16.83 | 6.34 → 6.46 |

  `--season --runs 60` (780 games a row, so about ±2.5 points of noise on a difference):

  | Rival | Greedy stand-in wins | Points proxy; rival | Standard stand-in wins | Points proxy; rival |
  |---|---|---|---|---|
  | Easy | 0.718 → 0.758 | 17.4; 10.7 → 19.6; 9.8 | 0.718 → 0.763 | 17.0; 10.7 → 19.2; 9.9 |
  | Standard | 0.540 → 0.587 | 16.4; 15.6 → 17.9; 15.4 | 0.485 → 0.573 | 15.8; 15.7 → 17.7; 15.3 |
  | Hard | 0.464 → 0.462 | 14.2; 15.3 → 15.3; 16.8 | 0.472 → 0.442 | 14.1; 15.2 → 14.6; 16.3 |

* Bonus cards played per game by the stand-in: about 4.9 → 1.5. Its cards played with a
  TIRED player: 14-15% → 21-23% (greedy).
* Building a week-13 rival (median ms): Easy 24 → 25, Standard 54 → 60, Hard 60 → 75.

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
  ([docs/player-perks-proposal.md](player-perks-proposal.md)).
- [x] Make player perk descriptions fully readable: a card line on draft cards
  and Depth Chart fronts, the full rules in the draft perk box and on card backs.
- [x] Implement the approved player perk effects for both teams, with typed
  activations on match events, outcome-strip callouts, Play Log entries,
  preview notes, ready/used badges, Read Keys (L4), and Green Dog (L6).
- [x] Bring Bait & Jump (C6) and Keep Read (R2) back into their Rare tier: both
  are now once per half (C6 4.7 → 1.9, R2 2.8 → 1.8 fires per game; proposal §8).
- [x] Limit bonus cards to once per half: each copy once per half (overtime
  is one half), Challenge included; a played copy stays in the discard pile,
  tagged USED · BACK AT HALFTIME, out of every reshuffle until the redeal.
  Uses are rebuilt from events, so nothing new is saved. Measurements are
  under Project plan step 23.
- [x] Define and implement the approved Option / Spread fourth-down perk:
  +1 yard on a non-turnover run or completed pass when going for it. This value
  is provisional and should be revisited during balance work.

## Later game systems

- [x] Implement the recurring three-part pre-game shop framework with shared
  AP, seeded rarity offers, player upgrades, and permanent slot unlocks.
- [x] Add the individual-player Power, Stamina, and Volatility upgrade
  catalog, including run-long and next-match effects.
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
- [x] Give local AI opponents their own names and team colors: a 100-team
  catalog, a per-run draw of ten scheduled rivals and ten playoff reserves,
  rival colors on the match, result, bracket, and shop screens, and save
  format 4.
- [x] Add the first named coach-upgrade catalog, run-unique purchase history,
  typed effects in match resolution/estimates, future-shop AP bonuses, and a
  one-time Bye Week purchase that skips a scheduled week without a match.
- [x] Make coach-upgrade effects fully inspectable in the shop and Depth Chart,
  preview live normal-play clock values, apply family yardage upgrades in the
  beneficial direction for positive and negative gains, and clarify conditional
  Field-Goal Lab probability.
- [x] Implement an eight-team, single-elimination playoff bracket after week
  10: seeding by regular-season losses, a shop before each round, tougher
  rivals each round, AI-vs-AI results, a bracket screen, CHAMPION and
  ELIMINATED endings, and save format 3.

## First-time player evaluation (2026-11-25)

A fresh playthrough of the desktop app plus 360 simulated runs (random,
"biggest number", and Hard-AI-logic players; shop choices were random). Goal:
one run should take 15-30 minutes, so defense stays light.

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

## Secret defense calls and the perk tray (2026-11-25)

- [x] The defense call is secret from the offense (see
  [rules/defense.md](rules/defense.md)): the field,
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

## Planned features (2026-11-27)

- [x] Transfer player upgrades (Rare and Very Rare), built from the approved
  [docs/transfers-proposal.md](transfers-proposal.md) (save format 8):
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
- [x] AI shopping parity ([docs/ai-shopping-proposal.md](ai-shopping-proposal.md),
  approved and built, save format 9): each rival is rebuilt at match start from
  its own seeded draft plus a simulated shopping history through the real shop
  (shops before weeks 1..N-1), with Easy / Standard / Hard shopping policies
  and offsets that ease in from -1.0 / -0.5 / -1.0 in week 1 to 0 / -1.5 / -2.5 by
  week 3 (`difficulty_power_offset`); today's extra deck cards by difficulty and round
  are gone; rivals play the Draw and Discard cards they buy.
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
  [docs/play-rebalance-proposal.md](play-rebalance-proposal.md) with every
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

## Practice match on the simpler rules (2026-12-27)

The first piece of [simpler-game.md](simpler-game.md): PRACTICE MATCH on the main menu, with its own engine
(`src/engine/practice_*.py`) and screens (`src/ui/practice_*.py`). The run is unchanged but for its RETURN and KICKOFF buttons.
Screenshots of the real window: [mockups/simpler/build/](mockups/simpler/build/).

The rough model's yards (4 / 5 / 5 / 7) became 5 / 6 / 6 / 8; a scheme still takes 5 and gives 3. Measured with
`scripts/measure_practice_match.py --games 6000` (about 1.3 points either way):

| Player | Wins | Touchdowns a drive, user / rival |
|---|---|---|
| Choosing well: BALANCED / RUN / PASS | 59 / 61 / 58% | 46-49% / 38-40% |
| Random cards: BALANCED / RUN / PASS | 35 / 42 / 39% | 30-37% / 45-47% |
| Choosing well, +1 / +2 yards on every play | 65 / 68% | 54 / 58% |
| Only one play, over and over | 11-21% | 6-19% |
| Choosing well without the scheme in the yards | 48% | 36% |

* **Open: exact yards name the rival's scheme** to anyone who compares cards: the first hand of a drive settles it 98% of the time, worth
  about 11 points of wins. See FUTURE_WORK.md.
* Filled in, not asked for: no tries, safeties, blocks, or coin-toss popup; next score wins in overtime (14% of matches tied before it);
  players rest and hands are new each drive.

### Green boxes and matrices (2026-12-27, after the user played it)

"It makes much more sense." Then, agreed with the user: a fixed range per play with a green box that the scheme, power, stamina, and bonuses
move; chances that follow the box; fixed player matchups; a small matrix for each play and each scheme instead of arrows; hidden power for the
rival's defenders. `--games 3000`, about 1.8 points either way:

| Player | Wins | Touchdowns a drive, user / rival |
|---|---|---|
| Choosing well: BALANCED / RUN / PASS | 62 / 62 / 61% | 48-50% / 38-41% |
| Random cards: BALANCED / RUN / PASS | 26 / 31 / 27% | 28-31% / 51-53% |
| Choosing well, -10 / +10 / +20 / +50 power on all four players | 49 / 68 / 75 / 83% | 38 / 56 / 64 / 75% |
| Only one play, over and over | 21-26% | 12-20% |

* Chances moving 1% a yard made a good player win 70-73%, so they move half as fast. The rest was information (the user sees the box and the rival
  can't), so rivals got 10 more power, in the open.
* The first hand still proves the rival's scheme in 89% of drives (97-98% before): a BAD or GOOD scheme moves a box further than any defender can.

## Godot trial: rebuild step 0 (2026-12-27)

The practice match rebuilt in Godot 4.8 (`godot/`) in the approved look, with perks and tries added. The user: speed perfect, no confusion, "10 times better" than
today's version. **The game moves to Godot**; the plan is [simpler-game-plan.md](simpler-game-plan.md).

* Rechecked: 754 rule checks, 6,000 random matches finished, 300 matches the same as Python's, all in 13 seconds.
* A careful simulated player wins about 59% without perks and 70% with them (2,100 matches each); rivals have none.

## Rebuild step 1: the rest of the match rules (built 2026-12-27, not yet tried by the user)

One table for 12 head coaches, 14 assistants, 12 perks, 8 cards, and the upgrades; player stats; coin toss; Challenge; five cards; coaches on the
sideline; a try-out page. Rules: [rules/match.md](rules/match.md). Pictures: `mockups/godot/step1/`.

* Only the coin toss stopped being compared with Python (its match has none). The comparison starts from the kickoff Python chose.
* The rejected looks now use their own frozen copy of step 0's numbers (`godot/looks/old_play_rules.gd`), so the rules can change without breaking them.
* With coaches beside them the cards sit slightly closer together, same size. Five cards are narrower: five full-width ones can't fit.
* **How much each moves a careful player's wins** (`godot/make/measure.sh 5000`: 5,000 matches each, the same ones for every team; 63.7% with nothing on;
  margins 0.5 to 1.7 points). One item at a time, on the balanced deck, against a rival with no items. A perk is on one player, each in turn.

| | Over 7 points | 3 to 7 | 1 to 3 | Under 1 |
|---|---|---|---|---|
| Head coaches | Takeaways 9.0, Many Plays 8.6 | Big Hand 5.9, Run Heavy 5.7, Pass Wall 5.5, Pass Heavy 4.9, 4th Down 4.6, Same Play 4.5, Run Wall 4.2, New Defense 3.6 | Wear Down 2.7 | Same Defense 0.8 |
| Assistants | Two-Minute Drill 9.5, Front Seven Film 8.7 | Balanced Attack 6.5, Ground Game 5.7, Pass Blanket 4.8, Fourth-Quarter Conditioning 3.9, Air Show 3.8, Ball-Security Clinic 3.8, Run Stuffers 3.4, Go-For-It Coach 3.1 | Open Field 1.6, Bombs Away 1.5 | Vertical Threat 0.3, Iron Lungs 0.3 |
| Perks | - | Ball Hawk 4.4 | Closer 2.8, Wild Card 2.1, Shapeshifter 1.9, Bruiser 1.6, Sure Hands 1.6, Last Stand 1.5, Clutch 1.3, Broken Record 1.2, Iron Man 1.1, Home Run 1.0 | Stubborn 0.9 |

* The simulated player ignores stamina and doesn't build around an item, so items that need a plan (Same Defense, Iron Lungs, Stubborn, Same Play) read low.
  Nothing was rebalanced: that is step 3.

### Stamina, SLOWED, and coach names (2026-12-28, after the user tried step 1; not yet tried again)

* **Everyone has 4 bars, and stamina (GOOD, NORMAL, BAD) is how fast they drain:** half a bar, 1, or 2 a play. It replaces 3, 4, or 5 bars and their
  special rule. A picked card shows its cost as hollow bars. "+1 stamina bar" became "Loses half a bar less"; a defender's became "Tired scheme stops
  1 more yard". The numbers in the step 1 table above for Fourth-Quarter Conditioning, Iron Man, and tired schemes are from before this.
* **STOPPED!** now needs 3 yards or fewer and no first down; otherwise the right scheme says **SLOWED**. One rule, `Rules.matchup`.
* A lit head coach shows his name as well as what he adds.
* `godot/make/measure.sh 6000 stamina`: 6,000 matches each, the same ones for every team, 63.9% with everyone NORMAL and nothing on. Not rebalanced.

| Against NORMAL | Win rate, in points | Margin |
|---|---|---|
| All four offense players GOOD / BAD | +3.6 / -6.2 | 1.1 / 1.4 |
| One offense player GOOD / BAD | +0.7 / -1.3 | 0.7 / 0.9 |
| All four defenders GOOD / BAD | 0.0 / 0.0 | 0.8 / 0.5 |
| One defender GOOD / BAD | +0.3 / +0.2 | 0.4 / 0.2 |
| Fourth-Quarter Conditioning | +3.6 | 1.1 |
| Wear Down (head coach) | +2.7 | 1.1 |
| Bruiser | +1.4 | 0.9 |
| Iron Man | +0.8 | 0.7 |
| Same Defense | +0.8 | 1.0 |
| Stubborn | +0.7 | 0.5 |
| Player's stamina upgrade | +0.7 | 0.7 |
| Fresh Legs, on one card | +0.3 | 0.5 |
| Defender's stamina upgrade | +0.3 | 0.4 |
| Iron Lungs | 0.0 | 0.8 |

* **A defender's stamina hardly matters** to this simulated player, who just picks another scheme when one is tired. Step 3 should look at it.

## Rebuild step 2: the run core (2026-12-29)

The draft, deck, shop, rivals, season, playoffs, and saving, with no screens. Rules: [rules/season.md](rules/season.md). About 1,170 new lines of rules and saving, against
an estimate of 1,500. `godot/make/season.sh` prints a whole run.

* **In the match:** a hand of 3 (4 with Big Hand); no ceilings on chances, only 100% in all; tired players lose extra big play chance, and tired schemes half their
  defender's extra turnover chance. The Python comparison still passes, asking for a hand of 4.
* **First guesses, not balance.** A simple simulated player that shops sensibly but without a plan, 200 runs each (`make/seasons.sh`):

  | | FIRED | ELIMINATED | CHAMPION | Average record |
  |---|---|---|---|---|
  | Easy | 4% | 44% | 51% | 8.8-1.0 |
  | Standard | 40% | 46% | 14% | 6.8-2.1 |
  | Hard | 79% | 17% | 4% | 4.8-2.7 |

* **For step 3:** on Standard this player wins 84% of week 1 and 58% of week 10, so the start is easier than the plan's 55 to 60%.

## Rebuild step 3: balance (2026-12-29)

Prices, rarities, sizes, item numbers, and rivals. Rules: [rules/match.md](rules/match.md), [rules/season.md](rules/season.md). Pictures: `mockups/godot/step3/`.

* **Tired:** each whole bar lost costs 20 power (2 yards), was 10. A card never shows less than 0 power.
* **Prices, one a kind:** player upgrade 3, new play 2 (a Very Rare one was 4), assistant coach 4 (was 3, 4, or 6), Transfer 5 (was 4, and it now has 20 more power than a drafted
  player), scheme upgrade 2 (was 3). Bye Week 6, Challenge 4, card upgrade 4, and Remove One Card 2 didn't change.
* **Offered:** 4 parts Common, 3 Uncommon, 2 Rare, 1 Very Rare, among those unlocked.
* **Player upgrades:** power +10 became +10/20/30/40; big play +3% became +8/16/24/32%; stamina half a bar less became half/1/1 and a half/never; turnover +2% became
  +3/6/8/10%. Defenders' stamina is no longer sold.

| Item | Before | After |
|---|---|---|
| Head coaches | | |
| Many Plays | Window +2 | Window +1 |
| Same Play | Window +2 | Window +3 |
| Same Defense | Never tired | Stops 2 more yards, not fewer |
| Takeaways | +2% turnover | +1% |
| The other eight | | No change |
| Assistant coaches | | |
| Vertical Threat | Max yards +3, Common | +10, Common |
| Go-For-It Coach | 4th down: Window +2, Common | No change |
| Open Field | +3% big play, Common | +5%, Common |
| Bombs Away | +3% big play, Common | +6%, Common |
| Iron Lungs | Tired schemes stop only 1 fewer, Common | Same scheme: stops 1 more, not fewer, Common |
| Ball-Security Clinic | -2% turnover, Uncommon | -3%, Uncommon |
| Air Show | -5% incompletion, Uncommon | -6%, Uncommon |
| Run Stuffers | +4% loss, Common | +8%, Uncommon |
| Fourth-Quarter Conditioning | Half a bar less, Rare | Uncommon |
| Ground Game | Window +1, Uncommon | Rare |
| Balanced Attack | Window +1, Uncommon | Rare |
| Pass Blanket | +5% incompletion, Common | +8%, Rare |
| Two-Minute Drill, Front Seven Film | +10 power, Very Rare | No change |
| Perks | | |
| Clutch | Window +3 | Window +4 |
| Broken Record | Window +2 | Window +3 |
| Home Run | +5% big play | +8% |
| Sure Hands | -2% turnover | -3% |
| Last Stand | Rival window -2 | -3 |
| Ball Hawk | +3% turnover | +2% |
| Stubborn | Never tired | Stops 2 more yards, not fewer |
| Wild Card, Iron Man, Closer, Bruiser, Shapeshifter | | No change |
| Plays | | |
| REPEAT | +2, Common | +3, Uncommon |
| RED ZONE | +3, Uncommon | +4, Uncommon |
| LAST 2:00 | Half the clock, Uncommon | No change |
| SWITCH | +2, Common | Rare |
| COPIES | +1 per 2 in deck, Rare | No change |
| FRESH LEGS | No stamina, Very Rare | No stamina and +8% big play, Rare |
| GROWS | +1 each use, Rare | +2, Very Rare |
| WEAR DOWN | Next scheme +2, Very Rare | +4, Very Rare |

**What each is worth**, in points of wins for the good simulated player (`make/measure.sh`, about 1,050 matches on numbers never tuned on; margins 2 to 4 points, so
neighbors can swap places). Items changed after that run are from a second one of 1,500 to 2,800 matches.

* Player upgrades, by size: power 5, 8, 9, 11; big play 2, 6, 8, 10; stamina 3, 3, 3, 3; defender power 5, 5, 7, 11; turnover 5, 8, 10, 12; scheme upgrade 0 (1 in an earlier run).
* Head coaches: Big Hand 10, Run Heavy 8, Pass Wall 7, Pass Heavy 7, New Defense 7, Same Play 5 (15 with a plan), Run Wall 5, Takeaways 5, Same Defense 5, Wear Down 5, Many Plays 4,
  4th Down 3.
* Assistants: Two-Minute Drill 12, Front Seven Film 11, Ground Game 8, Balanced Attack 7, Pass Blanket 7, Ball-Security Clinic 7, Fourth-Quarter Conditioning 6, Run Stuffers 5, Air
  Show 2 to 6, Iron Lungs 3, Bombs Away 3, Go-For-It Coach 2, Vertical Threat 2, Open Field 1 to 5.
* Perks, on one player: all between about 0 and 4, too close to rank. With a deck built for it, Iron Man is +26 and Broken Record +10, but that deck alone costs 40.
* One play in place of a plain one: GROWS 2.9, WEAR DOWN 2.2, SWITCH 2.0, COPIES 1.8, FRESH LEGS 1.4, REPEAT 1.2, RED ZONE 1.1, LAST 2:00 1.1 (margins 0.7).
* One play added to the deck: a plain one 1, WEAR DOWN 6, the rest 1 to 3 (margins 4, so only WEAR DOWN is surely above 0).
* A Transfer: +8 on offense, +7 on defense (margins 2), for a drafted team without upgrades. Trimming 1, 2, 3, and 4 plain cards: +1, +1, +2, +10 (margins 3).

**Whole runs** (`make/seasons.sh`). Good player: 1,078 Easy and Standard runs, 980 Hard. New player: 490 Easy and Standard, 210 Hard.

| | FIRED | ELIMINATED | CHAMPION | Record | Wins in weeks 1 to 10 | Playoffs |
|---|---|---|---|---|---|---|
| Easy, good | 8% | 42% | 50% (±3) | 8.7-1.0 | 93 93 91 91 92 86 87 87 86 87 | 81 80 84 |
| Standard, good | 41% | 36% | 23% (±3) | 6.7-2.0 | 87 85 83 79 75 73 70 67 67 69 | 67 71 82 |
| Hard, good | 80% | 12% | 8% (±2) | 4.3-2.7 | 72 67 59 63 63 53 52 56 54 56 | 63 73 83 |
| Easy, new | 46% | 48% | 7% (±2) | 7.1-2.1 | 94 90 92 87 86 75 64 59 59 47 | 44 48 57 |
| Standard, new | 82% | 17% | 2% (±1) | 5.3-2.7 | 89 88 83 72 62 53 48 35 33 37 | 41 46 57 |
| Hard, new | 96% | 3% | 1% (±1) | 3.5-3.0 | 73 67 56 54 51 38 35 30 24 46 | too few |

Some Easy and Standard runs were played just before the last item changes, and the new player's Hard runs just before the last small change to Hard; none differed by more than the margins.
Later weeks and rounds count only the runs that got there, which are the stronger ones.

* **Builds** on Standard (280 runs each): run 76.5% of matches won, pass 76.2, balanced 76.0, defense-first 72.1. CHAMPION 23, 29, 23, and 16% (margins 4 to 5).
* **Everything into one player** (210 each): WR 72.5% of matches and 25% CHAMPION, QB 68.4 and 11, RB 65.9 and 12, O-line 65.3 and 12 (margins about 5).
* **A match** (Standard): 41 plays (22 yours), 4.8 drives a side, 26 points (22 in week 1, 34 in the playoffs), 46% within 8 points, 17% within 3, 5% in overtime.
  Within 8: Easy 30%, Hard 61%.
* **The first hand gives the scheme away**, counting only what a person can work out: 53% of drives. By week on Standard: 83 82 81 72 64 61 51 44 40 31%, then 9, 3, and 2% in the
  playoffs. The old 89% was a looser count, so don't compare them directly.
* **What the good player buys** (Standard): player upgrades 53% of its AP, assistant coaches 25, next day 9, slots 8, Remove One Card 5, Transfers 2, Bye Week 2, new plays under 1. In week 10 it
  owns 0.2 special plays in a deck of 5.
* **Not balanced:** stamina upgrades. Their bigger sizes add nothing for this player, who rests tired ones, so a Very Rare one is about 8 points behind +40 power. New plays: replacing a
  card is good, but the shop only adds them.

## Rebuild step 3B: smaller upgrades and equal rarities (2026-12-29)

The user made power upgrades smaller and every unlocked rarity equally likely. Piling up big play and turnover beat everything, so those shrank too, and everything measured in
power was fitted again. It replaces the numbers of step 3 above. Rules: [rules/match.md](rules/match.md), [rules/season.md](rules/season.md).

| | Step 3 | Now |
|---|---|---|
| Power upgrades | +10, 20, 30, 40 | +2, 4, 6, 8 |
| Big play | +8, 16, 24, 32% | +2, 4, 6, 8% |
| Turnover | +3, 6, 8, 10%, from Common | +1, 2, 3%, from Uncommon |
| Stamina | Half a bar, 1, 1 and a half, never | No change |
| Player upgrade price | 3 AP | 2 AP. No other price changed |
| Two-Minute Drill, Front Seven Film | +10 power | +8 |
| Transfer | 20 more power than a drafted player | 8 more |
| GROWS | +2 yards each use | +1 |
| Rarity odds | 4, 3, 2, and 1 parts | Equal, among those unlocked |
| Rivals' power | Steps of 10 | Steps of 2, and uneven |
| Rivals, power more for each player: week 1, week 10, final | | Easy 4, 49, 79. Standard 10, 65, 94. Hard 17, 73, 107 |

* **Why turnover starts at Uncommon:** +1%, the smallest it can be, is already worth as much as +4 power. With +1% as Common, a player who skipped turnover won 7 to 9% of titles against
  24% for a mix.
* **Why GROWS shrank:** at +2 it was worth 5.4 points of wins against 3.1 for the other Very Rare play, and runs without it won 6% of titles instead of 21%. Now both are about 3.
* **A saved run** goes on with what it had: Transfers keep their power, the rivals follow the new table, and a match being played keeps its rival. Upgrades it owns have the new sizes; a +10% turnover upgrade became the biggest one (save version 3).

**What each is worth**, in points of wins (`make/measure.sh`, 420 to 1,050 matches on numbers never tuned on). The team is now a drafted one with a few upgrades against week 3's
Standard rival, so don't compare with step 3's list.

* One player's upgrade, by size: power 0.7, 1.1, 1.4, 2.2; big play 0.2, 1.0, 2.1, 3.0; stamina 0.7, 1.4, 1.8, 1.7; defender power 0.6, 1.4, 1.8, 2.4; turnover 1.2, 2.2, 4.1; scheme 0.5 (margins
  about 1).
* Three Very Rare ones on all four players: power 17, big play 24, defender power 21, turnover 25 (margins 6).
* Assistants: Front Seven Film 11, Two-Minute Drill 9, Ground Game 9, Balanced Attack 7, Pass Blanket 7, the other nine 1 to 6 (margins 5). Head coaches: Run Heavy 9, the rest 5 to 7 but Same
  Defense 1, or 5 with a plan.
* A Transfer: +7 on offense, +3 on defense (margins 3). Trimming 1, 2, 3, and 4 plain cards: -1, 0, +7, +10 (margins 5).

**+2 and +4 power on the cards you see** (Standard, the good player): +2 for a player changes his card on 15 to 21% of looks, +4 on 30 to 42%.

**Whole runs** (420 good and 210 new players each, on numbers never tuned on):

| | FIRED | ELIMINATED | CHAMPION | Record | Wins in weeks 1 to 10 | Playoffs |
|---|---|---|---|---|---|---|
| Easy, good | 8% | 45% | 47% (±5) | 8.7-1.0 | 92 88 90 88 89 90 90 91 89 86 | 85 79 76 |
| Standard, good | 26% | 54% | 20% (±4) | 7.3-1.8 | 83 84 86 82 85 79 77 76 77 72 | 68 61 64 |
| Hard, good | 55% | 36% | 8% (±3) | 5.7-2.4 | 73 71 72 70 73 73 71 70 64 66 | 61 57 54 |
| Easy, new | 39% | 57% | 4% (±3) | 7.0-2.1 | 90 88 86 84 84 77 62 69 62 53 | 43 45 36 |
| Standard, new | 77% | 22% | 1% (±1) | 5.3-2.7 | 86 79 80 71 71 61 50 40 44 33 | 35 35 33 |
| Hard, new | 92% | 8% | 0% | 4.0-2.9 | 79 65 70 61 53 46 32 28 43 36 | too few |

* **The final is the hardest.** Later rounds count only the teams that got there, which are the stronger ones. When every playoff team played all three rounds, it won 83, 77, 61% on Easy, 64, 54, 43% on
  Standard, and 52, 42, 30% on Hard.
* **What a player favors** (Standard, 280 runs each; the mix is the 420 above):

  | Favors | Matches won | Playoffs | CHAMPION |
  |---|---|---|---|
  | A mix | 78.4% | 68 61 64 | 20% |
  | Turnover | 76.5% | 60 69 47 | 13% |
  | Stamina | 74.7% | 56 50 39 | 7% |
  | Big play | 74.2% | 57 42 51 | 8% |
  | Power | 73.9% | 57 50 36 | 6% |

* **Builds** (280 runs each): balanced 78.9% of matches and 23% CHAMPION, run 78.2 and 19, pass 76.6 and 16, defense-first 74.3 and 7.
* **A match** (Standard): 41 plays (22 yours), 4.1 drives, 24 points, 51% within 8 points, 16% within 3, 7% in overtime.
* **What the good player buys** (Standard): assistant coaches 34% of its AP, player upgrades 30, next day 13, Remove One Card 7, slots 6, schemes 6, Transfers 5, card upgrades 3, new plays 2,
  Challenge 2, Bye Week 1, and 9 back from selling coaches. In week 10 it owns 1.5 special plays in a deck of 5.
* **Not balanced:** in the playoffs a mix still beats any one kind. Stamina's Very Rare size is no better than its Rare one. The first hand leaves only one possible scheme on 60% of drives
  (53% before), mostly because it no longer gets better late in a run.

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

## Rebuild step 4A: pictures of the main screens (2026-12-29)

Pictures only, for the user to pick from: shop A, B, and C, draft A and B, coach pick A and B, and one result. In `docs/mockups/godot/step4/`, with each screen's versions side by side
in `compare-*.png`. The match and the rules did not change. What each screen shows: [VIEWS.md](../godot/VIEWS.md).

* **Content** comes from a real run (number 1199) through the real rules, set to week 1 or 8. The result's scores and team stats are made up, because the match doesn't count them yet.
* **Every offer the shop can sell** was drawn into every shop version at every size, and all fit.
* **Assistant coaches** have pictures in Godot now, 288 pixels, drawn by the Python game's own code. They are flatter than the painted faces.
* **Left out so nothing is crowded:** the next opponent's power numbers in the shop, and the next opponent on the result.
* **Too small for a thumb on an iPhone** (44 points suggested): PAUSE is 70 by 37, SELL 41 by 27.

### Round 2 (2026-12-29)

The user picked coach pick A, draft A, and shop A, and asked for changes. In `docs/mockups/godot/step4/round2/`, with `compare-*.png` side by side. The versions not picked are gone from `godot/screens/`; round 1's pictures stay.

* **Every screen:** the Python game's plain green field and gray boxes, one flat color behind each face, and the season's progress bar on top.
* **Coach pick:** a picked coach gets a lighter gray, a gold edge, and HIRED.
* **Draft:** your two coaches along the top, real stats with small arrows, power in the list, and a drafted player's whole card when you point at him.
* **Result:** both helmets and WIN or LOSS on one scoreboard; the season as ten tiles, green or red, under each team's color. A match can't end in a tie.
* **Shop:** thick rarity borders, faded locked slots, a see-through BOUGHT window, and SELL only on the coach you select. Still to pick: the second rarity mark (diamonds, word, or color tab) and the bought look (window, stamp, or check).
* **The match** is drawn both ways in `compare-match.png`. Its own files did not change.

### Final picks (2026-12-29)

Pictures in `docs/mockups/godot/step4/round3/`. The coach pick, result, and both shop pop-ups were right as drawn. Picked or changed:

* **Rarity:** a thick border with the rarity's name on a tab of its color (option C). **Bought:** the slanted stamp (option 2), gray instead of green.
* **Full of coaches:** the offer says only SELL A COACH FIRST; the game never suggests which one.
* **Progress bar:** the draft is a plate that says DRAFT, with a gap before week 1 like the one before the playoffs.
* **Draft:** the players behind a drafted player's card are dimmed about half as much.
* **The match** takes the new look (`round2/compare-match.png`). It is built in step 4B; the match has not changed yet.
* **Colors (added the same day):** offense is red and defense is blue everywhere, in place of runs red and passes blue. In the draft the picked player is bright and the others faded.
  `round3/compare-match.png` shows the match this way; it replaces round 2's.

## Rebuild step 4B: a run you can play (2026-12-29)

A whole run in Godot, from coach pick to an ending, in the look picked in step 4A. Not yet tried by the user.

* **One run, one save.** `game.gd` picks the screen from the run's own state, and every decision, the match's too, goes through `SavedRun.decide()`. Continuing goes on at the same panel.
* **The match** has the new look. The new assistant pictures were unreadable beside it (about 24 pixels), so those tiles keep the play symbols.
* **Real screens against `round3`:** the same pixel for pixel, but for corrected stats, SELL's new place, CHALLENGE on an iPhone, and a slightly smaller rival name in one result.
* **Stats:** counted in the match, saved (version 4), undone by CHALLENGE. A player's numbers come from the card he would play.
* **Stand-ins:** main menu, team, playbook, pick a card, depth chart, bracket, endings, pause.
* **Playtest log:** the hand is written without its windows and chances, which could give the rival's scheme away.
* **Smoothness** (1280x720, on the user's Mac): 60 pictures a second while something moves, 54 to 55 over the 2 seconds in which a new week opens, because its first picture takes about 0.2 seconds; none are drawn
  while nothing moves.
* **Checks:** `make/play_runs.sh` plays runs by mouse and touch, closes and continues on every kind of screen and in matches, and compares each with the same decisions made without screens.
* **Pictures to pick from:** `docs/mockups/godot/step4b/compare-*.png`, and `menu-moving.html` for the menu's movement.

### Final picks (2026-12-30)

Pictures in `docs/mockups/godot/step4b/final/`, `compare-*.png` side by side; `menu-moving.html` shows the menu's movement. The versions not picked are gone from `godot/tests/looks.gd`; their pictures stay one folder up.

* **Main menu:** A, with COLLECTION, SETTINGS, and QUIT one under another, each as wide as CONTINUE. On an iPhone the logo is on one line so they all fit.
* **Playbook and pick a card:** A. The layout is final; what a play looks like in it may still change.
* **Depth chart:** A, with the shop's purple tab saying ASSISTANT COACHES above them.
* **Team page, bracket, endings, pause, Collection:** as drawn.

## Rebuild step 4C: the last screens (2026-12-31)

Every screen is real. Not yet tried by the user. Pictures: `docs/mockups/godot/step4c/built/`.

* **Screens:** main menu, team page, playbook, pick a card, depth chart, bracket, the three endings, and pause, as picked in `step4b/final/`, and new: Collection and settings. The stand-ins and the drawn looks are deleted.
* **Playbook cards** share the match card's drawing. A column with more cards than fit scrolls, so words never get tiny.
* **Stamina** is shown as a number, from one function (`PlayRules.stamina()`). Tiring, bars, prices, and chances did not change. A test compares each line with what the player's number really does.
* **Settings:** FULL SCREEN and PLAYTEST LOG. `team.json` is version 2; teams and runs saved by step 4B's code were loaded and continued in temporary folders.
* **Movement:** the menu draws its still parts once and only its flags, crowd, and lights again, about 32 pictures a second and 13% of one processor core. The paper on CHAMPIONS falls for 4 seconds. Every other screen draws nothing while nothing moves.
* **On an iPhone** the CHALLENGE flag stands upright, and long offers in the shop keep their picture.
* **Different from the picked pictures:** special cards show their upgrade line too; PICKED is on the card's name band, so the face stays visible; pause has COLLECTION and only the two settings.
* **Two Collection fixes (2026-12-31):** the largest stamina upgrade shows 100, not "FREE", and a name too long for its band (FOURTH-QUARTER CONDITIONING) is squeezed sideways to fit. `screen_pictures.sh` now reports any name too wide for its band.

## Rebuild step 4D-1: who faces whom, stamina, and words (2026-12-31)

The rules part of what the user asked for after the big playtest ([the list](playtest-2026-12-31.md)). Not yet tried by the user.

* **One leader a drive.** The defender who leads the scheme faces every play. Only his power, perk, turnover stat, upgrades, and stamina count.
* **One stamina for both sides,** a percent in the match and a rating everywhere else ([match.md](rules/match.md#getting-tired)). "A scheme used twice in a row stops fewer yards" is gone, and USED AGAIN with it.
* **New sizes:** ratings 60, 50, 40 (Transfers up to 70), upgrades +4, 8, 12, 16, Wear Down -20, Bruiser -30, Fourth-Quarter Conditioning and Iron Lungs +20. USED LAST DRIVE takes 3 yards off the rival's
  window with Stubborn and 2 with Same Defense. Defenders can buy stamina. Iron Lungs can be offered with Same Defense.
* **Bonuses always show:** the matchup is held to the bar first, then bonuses are added.
* **Cards:** POWER and BIG PLAY in boxes of their own, the word STAMINA with four bars that can be half full and run from red to green, on offense and defense cards.
* **Saves:** version 5. Real version 4 saves, one in the middle of a drive, are in `godot/tests/old_saves/`.
* **Python comparison:** 300 matches still agree on a push turned into a window and chances, the scheme matrix, field goal odds, and how downs, clock, tries, and halves go. Taken out, because the rules changed on purpose: every live
  card's window, chances, power, and stamina, and tired schemes.

**Simulated seasons** (the good player unless it says new; titles, then matches won):

| | Before | After | Target |
|---|---|---|---|
| Easy | 45.5%, 87% | 52%, 90% | 1 in 2 |
| Standard | 17%, 77% | 23%, 80% | 1 in 5 |
| Hard | 7%, 70% | 10%, 72% | 1 in 15 |
| Easy, new player | 5%, 74% | 2%, 71% | |
| Standard, new player | 0%, 65% | 0%, 63% | |
| Hard, new player | 0%, 57% | 0%, 56% | |

"After" is 280 runs a difficulty, give or take 4 to 6 points, so each is within chance of its target. The good player wins a little more than before, partly because it also got better at choosing schemes; the new
player, who rests nobody on purpose, a little less. So difficulty was not changed.

| Standard, favoring | Before | After |
|---|---|---|
| a mix | 17%, 77% | 23%, 80% |
| power | 5%, 74% | 12%, 76% |
| big play | 12%, 75% | 6%, 75% |
| turnover | 15%, 77% | 19%, 77% |
| stamina | 4%, 74% | 12%, 79% |
| defense | 8%, 74% | 8%, 74% |
| runs | 18%, 77% | 21%, 77% |
| passes | 18%, 76% | 14%, 77% |

| Standard, every upgrade into | After |
|---|---|
| one linebacker | 7%, 72% |
| a linebacker and a cornerback, taking turns | 10%, 74% |
| a D-line and a safety, taking turns | 1%, 69% |
| a QB | 0.5%, 64% |
| an RB and a QB, taking turns | 3%, 68% |

None beats a mix. (Only the good and new players, stamina, and the one linebacker were run again after the two changes below; the rest had Same Defense at -3 and the stamina coaches at +10.)

**Two numbers were changed after measuring** (1,000 matches, points of wins added, give or take 3):

* **Same Defense is -2, not -3.** At -3 it was the strongest head coach (+14), and repeating blindly every drive (+13) was as good as choosing. At -2 it adds 8, like New Defense, and repeating every time adds 7; the good player repeats on
  59% of drives. A half has only about two defensive drives, so a leader used twice is never very tired. Stubborn stays at -3: one player of four, +4, used again on 38% of drives.
* **Fourth-Quarter Conditioning and Iron Lungs are +20, not +10,** which added nothing. Fourth-Quarter Conditioning now adds 3.

**Stamina for defenders is worth almost nothing** to a player who takes turns (Iron Lungs +0.3; +16 for all four defenders +0.3), because three of them rest every drive. It helps only with Same Defense or Stubborn (Iron Lungs
beside Same Defense: about 2 more). On offense +16 for all four players adds about 1. Not changed: the sizes were the user's.

**Secrecy:** the windows of a first hand leave only one possible scheme 90% of the time (87% before), 88% with the chances too (89% before). The fix to try is in [FUTURE_WORK.md](../FUTURE_WORK.md).

## Rebuild step 4D-1B: stamina that matters (2027-01-01)

Built on 4D-1 before the user tried it, because its stamina hardly mattered. The user's goal: power decides about 50% of a play, stamina 30%, big play or turnover 20%. Not yet tried by the user.
Where this differs from the section above, this wins. The rules: [match.md](rules/match.md#getting-tired).

* **Offense:** a play costs 2 bars at a rating of 40, 1 at 60, half at 70, nothing at 100. Half a bar back for each snap off.
* **Defense:** the leader pays a quarter of that after every play he faces, and his power and extra turnover chance drop during the drive. Nothing more when it ends.
* **Sizes:** Wear Down -10 and Bruiser -20 (doubled a day later, [below](#rebuild-step-4d-1c-wear-down-and-bruiser-doubled-2027-01-02)), Fourth-Quarter Conditioning and Iron Lungs +10. Ratings and upgrades as they were.
* **Screen:** bars fill to the real amount, a picked scheme says "-9% A PLAY", and the rival's drive shows my leader's bars and power dropping.
* **Saves:** version 6. **Rivals:** each player on Standard has 4 more power and on Hard 6 more, every week and round. Easy is as it was.

**What each stat is worth:** wins added when all four players of a side get it, on a team and against a rival with 55 in everything (1,400 matches, give or take 3; `make/measure.sh stats`).

| | Offense before | Offense now | Share now | Defense before | Defense now | Share now |
|---|---|---|---|---|---|---|
| Power, 40 to 70 | +33 | +23 | 63% | +32 | +21 | 43% |
| Stamina, 40 to 70 | +3 | +11 | 30% | +1 | +15 | 30% |
| +10% big play, or +5% turnover | +8 | +2 | 7% | +12 | +13 | 27% |

**Big play on offense is under its 20%**, and was left alone. An extra chance shrinks with stamina, players are tired far more often now, and a tired team has fewer good snaps to add to.
Tried in copies: extra big play that never fades +3.8; +15% in place of +10%, +5.6; +20%, +7.8 (19% of the total); +15% that never fades, +5.6; +15% with big plays half again as long, +6.9.

**Titles** (the good player 560 runs, give or take 2 to 4 points; the new player 280):

| | New rules, old rivals | New rules, new rivals | Target | New player |
|---|---|---|---|---|
| Easy | 56% | 56% (rivals unchanged) | 1 in 2 | 2% |
| Standard | 30% | 21% | 1 in 5 | 1% |
| Hard | 14% | 9% | 1 in 15 | 0.4% |

**Every upgrade into one defender beats a mix**, which it must not. The good player shares out the offense's upgrades and puts every defender's into one linebacker ("good MIX LB"): 28% of Standard titles, against 21% for a
mix. It was so before this step, by less (26% against 23%). Twelve upgrades on defense add 5 wins in 100 shared out, 12 on two defenders, and 24 on one; before, 0, 5, and 11. One leader faces every play, so the others' upgrades wait.
On offense a mix is best or level: 3.4 shared out, 3.0 on one, 2.5 on two; whole runs with one QB win 1%, an RB and a QB 5%.

| Tried in copies, with the old rivals | On one defender / shared out | Standard titles, one LB / a mix (140 runs each, give or take 6 to 8) |
|---|---|---|
| As it is (280 runs each) | +24 / +5 | 35% / 26% |
| The leader pays half, not a quarter | +25 / +4 | 37% / 38% |
| The rival expects last drive's scheme again | +23 / +4 | 30% / 30% |
| A leader used last drive gives their window 2 more yards | +18 / +6 | 27% / 21% |
| **Nobody leads two drives in a row** | +16 / +6 | **13% / 20%** |

Only the last one fixes it over a whole run; in single matches one defender is still ahead. It would also end Same Defense and Stubborn. Open: [FUTURE_WORK.md](../FUTURE_WORK.md).

**Items** (wins added, 1,000 matches, give or take 2 to 4, with the old rivals):

| Head coach | | Assistant | | Perk | |
|---|---|---|---|---|---|
| Same Defense | +6.4 | Two-Minute Drill | +7.0 | Stubborn | +4.7 |
| Run Heavy | +5.0 | Iron Lungs | +6.0 | Closer | +4.6 |
| Big Hand | +4.9 | Front Seven Film | +5.9 | Iron Man | +2.9 |
| Many Plays | +4.8 | Ground Game, Ball-Security Clinic | +5.0 | Wild Card, Sure Hands | +2.7 |
| 4th Down | +4.6 | Fourth-Quarter Conditioning | +4.5 | Ball Hawk | +2.0 |
| Run Wall | +4.2 | Balanced Attack | +4.0 | Shapeshifter | +1.6 |
| Pass Heavy | +3.6 | Run Stuffers | +3.5 | Home Run, Bruiser | +1.1 |
| New Defense | +3.0 | Pass Blanket | +3.0 | Clutch, Last Stand | +1.0 |
| Takeaways | +3.2 | Air Show, Vertical Threat | +2.4 | Broken Record | +0.9 |
| Same Play | +2.2 | Go-For-It Coach | +2.3 | | |
| Wear Down | +1.5 | Bombs Away, Open Field | +1.5 | | |

* **Almost nothing:** Wear Down, Bruiser, and Shapeshifter (2,100 matches, give or take 2; Takeaways too). At twice their size Wear Down adds 5.0 and Bruiser 3.0.
* **With a plan:** Same Defense +9.8, Stubborn +7.9, Iron Lungs +6.5. With a deck of mostly one play Iron Man adds 32 and Broken Record 13, but that deck starts 38 behind, so neither catches a normal one.
* **One player's stamina upgrade, by size:** offense 0.0, 0.9, 1.1, 1.4; defense 0.5, 1.6, 2.3, 2.3. Power's: 0.3, 0.4, 1.4, 1.4 and 0.8, 0.8, 1.3, 1.9 (give or take 0.5 to 0.9).

**A rival's drive** is 4.9 plays on average, and one in five has 8 or more. Your leader starts nearly full and ends with 54% (a middling team, week 3), and 8% end with nothing. Points were 13.6 to 13.4.

**Secrecy:** a first hand leaves one possible scheme 87 to 89% of the time from the windows, 88% before this step (now counting a leader with any stamina left). The user decided to leave the windows as they are.

## Rebuild step 4D-1C: Wear Down and Bruiser doubled (2027-01-02)

* **Sizes:** Wear Down -20, Bruiser -40. They add up, and a play still takes no more than he has left. The WEAR DOWN play card is as it was.
* **One line said once:** the gold STOPS MORE YARDS on a scheme card leaves out what his own perk adds (Shapeshifter), which the perk's line says. What the scheme stops is the same.
* **Decided by the user:** big play on offense stays as it is, and one star defender stays possible until the user has playtested it.

**What they are worth now** (4,200 matches against the stronger rivals, `make/measure.sh together 4200`):

| | Wins added |
|---|---|
| Wear Down | +4.3 (give or take 1.8) |
| Bruiser | +2.2 (1.2) |
| Both | +6.9 (1.8) |

Neither is among the very best. In 1,000 matches for every item (give or take 2 to 4), head coaches: Same Defense 7.3, Many Plays 7.1, Wear Down 6.2, Run Heavy 5.6, New Defense 5.5. Perks: Closer 4.0, Stubborn 3.6, Clutch 3.3, Wild Card 2.2, Bruiser 2.0.

**Standard titles,** the good player, which now knows these two are worth more: 24.5% (840 runs, give or take 2.9), from 20.9% (560 runs, 3.4). The target is 1 in 5. The rivals were not changed.

## Pictures of a new match layout (2027-01-02)

* **Pictures only.** Nine moments in versions A, B, and C at three sizes, a sheet of each side by side, and four stills of a card moving: `docs/mockups/godot/match-layout/`, from the real match's numbers. The user picked C the same day, with its assistant coaches one to a row, as in the shop; the pictures show that. Built in step 4D-2; A, B, and what drew them are deleted.
* **At 1280 wide,** piles, one card, and coaches: A 208, 173, 280; B 240, 173, 248; C 160, 200, 220. C's cards are wider than the 173 asked for: with the same things in the same order, only width makes them easier to read.
* **Skinny cards:** at 173, POWER stands over BIG PLAY and a scheme's play stands under STOPS and BEATEN BY. In all three, the stamina bars stand under their word. No words are under size 20.
* **On an iPhone** everything to press has at least 44 points, with the room around it that a thumb already gets, except C's rows of assistants: about 28 points each.

## Rebuild step 4D-2: the match layout, and Challenge as a card (2027-01-02)

* **The match looks like version C** of the pictures at all three sizes: deck and discard pile at the left, 200-wide cards, coaches in one column at the right. Cards move in well under a second and a press skips it.
* **Challenge is a card,** the first of a kind "special card" that later ones can join. The button, its 4 AP offer, and everything in the PLAYBOOK about what is left to draw are gone. Save version 7.
* **Sold like the other Rare cards:** SWITCH, COPIES, and FRESH LEGS each come in four plays, so `shop.gd` counts Challenge four times to make the four names equally likely. That is about 4.5% of PLAYBOOK slots in weeks 5 and 6
  and 3.4% later. The old offer was about 8%.

**What it is worth** (7,000 matches each, a middling team, `make/measure.sh challenge 7000`):

| | Wins added in 100 | In hand when it could be used | Used a match |
|---|---|---|---|
| Before: the button | +10.8 (give or take 1.0) | 100% | |
| One card | +7.0 (1.6) | 72% | 0.64 |
| Two cards | +10.4 (1.6) | 79% | 1.43 |
| Three cards | +13.0 (1.5) | 84% | 2.20 |

The good player spends a spare one on smaller losses than its last one, which is worth about 5 wins in 100 with two in the deck.

**Titles of the good player** (420 runs each):

| | Before | After | Target |
|---|---|---|---|
| Easy | 55.0% (4.8) | 61.0% (4.7) | 1 in 2 |
| Standard | 21.7% (3.9) | 25.7% (4.2) | 1 in 5 |
| Hard | 5.0% (2.1) | 8.3% (2.6) | 1 in 15 |

All three rose a little, each within or near what chance alone could do. It now puts 6% of its AP into new cards, where plays and Challenge together had 3%. The rivals, prices, and other odds were not changed.

## Rebuild step 4D-3: the shop and small fixes (2027-01-02)

How things look and read, from the big playtest. No rule, price, chance, or save changed. Not yet tried by the user. Pictures: `docs/mockups/godot/step4d3/`.

* **Plays in the shop** are the small card of the match's discard pile (`face_up`), with your own player at that position, so a Transfer changes them. The bonus is written beside the card and so isn't on it a second time.
  A play without one is called BASIC SHORT PASS with nothing beside it. Challenge has its own small card. PLAIN CARD is gone everywhere.
* **On a phone** an offer is only 130 tall, so the card is lower there: the same layout, with less room round the name. Tall hair now ends at the small card's edge, also on the discard pile.
* **Locked slots** have the offers' yellow price plate and stay faint. Slot 6 says UNLOCK SLOT 5 FIRST; before, pressing it offered slot 5.
* **Transfers** have a dashed border in their rarity's color.
* **Your players:** pointing at one, or a tap, opens his DEPTH CHART card under all eight, so it never covers a player. It covers some coaches while it is open.
* **Small fixes:** FINISH GAME under the final score, the Collection's CARDS tab, and a football that flies nose first with its laces rolling round it, as often and as long as before.
* **Tests:** `test_shop_screen.gd` reads what is really drawn. `test_season.gd` holds every offer of 24 random runs, recorded before the change.
