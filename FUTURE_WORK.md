# Future Work

Unfinished redesign work and open decisions. It is not a commitment to implement every idea
as written. Update it when work is completed or the design changes: move a finished step or
item to [docs/plan-history.md](docs/plan-history.md) and leave one line here for a step.

## Project plan (agreed 2026-11-27)

Work through these in order. Each step is its own prompt, playtested before the next.
Finished (details, measurements, and decisions in
[docs/plan-history.md](docs/plan-history.md)):

1. [x] Quick polish: names, wording, the rival drive chart and result box.
2. [x] Draft fix: equal odds for every player type, with stats per type.
3. [x] Kick menu on any down.
4. [x] Play-family rebalance: three runs and three passes.
5. [x] Transfers.
6. [x] AI shopping parity.
7. [x] Strategy build: swings, habits, setups, tired players, 12-minute halves.
8. [x] Quick fixes from the Hard playtest: plain card names, whole-number yards.
9. [x] Energy from bonus cards, and energy cards.
10. [x] Rarity unlocks by week.
11. [x] Shop layout and player popup.
12. [x] Faster tests.
13. [x] Bonus-only hand fix.
14. [x] Two-minute warning.
15. [x] Coin flip and college overtime.
16. [x] Smarter AI end-of-game kicking.
17. [x] Big cleanup: code, drawing and one style file, docs.

Why this order (2026-12-06 and 2026-12-07): rule changes before the retune, so it is tuned
once; the menu and teaching screens last, so they show the final game.

Retro pixel-art reskin (added 2026-12-09): every screen gets the 8-bit look
of the user's mockups (coach pick, player draft, shop, and match screens;
from the "Retro 8-bit game UI mockups" chat, saved and documented in
[docs/mockups/retro/](docs/mockups/retro/README.md)). It comes after the cleanup, so the prompts
are smaller and skip dead screens, and before the retune and playtests, so
the playtests cover the look that ships and How to Play pictures the final
screens. Presentation only: no rule, save, or balance change. Each step is
mockups first and playtested like the others. Mockup details that do not
match the game (TIMEOUTS on the scoreboard; a DRAFT / WK1-3 / BOWL tracker for
a 10-week run plus 3 playoff rounds) are settled in each step's questions.
18. [x] (2026-12-10) Reskin 1, the style kit: a pixel font with a license that allows a
    Steam release (for example Press Start 2P or Silkscreen, both SIL Open
    Font License), the color palette, and shared panel, button, tag, and stat-bar
    styles, plus the run tracker along the top. Applied where the shared
    widgets already draw; the screens follow in steps 19-22. Done with the
    mockups' own 5x7 font plus Jersey 10 for long text; rules in
    [docs/rules/screens.md](docs/rules/screens.md), before/after pictures in
    [docs/mockups/retro/step18/](docs/mockups/retro/step18/).
19. [x] (2026-12-11) Reskin 2: coach pick and player draft, in the mockups' layouts
    (CHOOSE YOUR STAFF with HOW IT WORKS; the draft's roster rows and stat box).
    Fixes step 18's leftovers: every coach name in one pixel-font size, and no
    player name or partner link cut with "...". Rules in
    [docs/rules/screens.md](docs/rules/screens.md), before/after pictures in
    [docs/mockups/retro/step19/](docs/mockups/retro/step19/). Follow-up fixes
    (2026-12-11): keys move from the card shown selected (arrows wrap round the
    cards, Tab reaches PAUSE after the last), the draft opens on its first card,
    an evenly spaced stat box with longer bars, and no background star touches
    text. Left over: the two longest perks (Trail Corner, Toss Keeper) still
    tighten their line spacing; 1600x900 was checked through the app's scaling,
    since this Mac's screen can't open a window that large (a 1440x776 window
    was checked too).
20. [x] (2026-12-11) Reskin 3: the shop in its mockup's layout (header with
    the big run tracker, rival box, and AP wallet; offer cards; the bottom bar
    with the first-visit tip in the hint's spot), the gold whistle before every
    AP amount, gray price buttons you can't afford, the raised selected card on
    the shop and Playbook, and draft-style Depth Chart cards. The player popup,
    rarity unlock popup, and Transfer confirm keep their step-18 style (neither
    popup shows an AP amount, so no whistle). Fixes step 20's leftovers (tiny
    Depth Chart art, the tracker squeezed beside the tip). Rules in
    [docs/rules/screens.md](docs/rules/screens.md), before/after pictures in
    [docs/mockups/retro/step20/](docs/mockups/retro/step20/). Left over: hover
    in the real-window screenshots is shown by keyboard focus (synthetic mouse
    moves don't reach a real window).
21. [x] (2026-12-11) Reskin 4: the match screen in its mockup's layout
    (scoreboard with big score and clock and PAUSE [ESC] at the top right,
    striped end zones lettered with each whole team name, the outcome strip,
    decks, and hand labels with the YOUR CALL tag) and its popups. Hand cards
    put each position beside its energy pips, use the big pixel font for the
    band and name, and change no font when selected; the hover tooltip sits
    beside the card inside the hand (never over the strip); STOPS is one size
    on every defense face (the pile popup now says STOPS, not VS); shop
    position names are one size; the drive box has big pixel scores; the coin
    is a stepped pixel sprite; the coin toss and 2:00 warning use the kit
    popup panel like pause, kick confirm, and the Play Log. Fixes step 21's
    leftovers. Rules in [docs/rules/match-screen.md](docs/rules/match-screen.md),
    before/after pictures in [docs/mockups/retro/step21/](docs/mockups/retro/step21/).
    Left over: defense-card bands say DEFENSE CALL in the narrow font (the
    wording rule wins over the mockup's big DEFENSE); long play names such as
    PLAY-ACTION PASS drop to the narrow font on hand cards; pile-top mini
    faces show no STOPS line; seconds read "22S" in the pixel font; hover in
    the real-window screenshots is shown by keyboard focus. The outcome
    strip keeps its detail line, callout pill, and prompt whole with the
    longest team names, the Green Dog strip with its three buttons included
    (pictures 12-16 in step21/).
22. [x] Reskin 5: everything else (done 2026-12-11): the main menu (the old
    main-menu redesign step), settings, How to Play, results, the playoff
    bracket, and the champion screen. The menu draws a cached pixel-art night
    stadium with the team helmet into the canvas (no window overlay), a big
    two-line pixel logo, and a framed kit side panel; How to Play sections are
    kit panels with icons; result stat bars use team colors only; long team
    names wrap whole on results, bracket, and champion; champion confetti and
    trophy are pixel art. Fixes step 21's menu leftover. Rules in
    [docs/rules/screens.md](docs/rules/screens.md) and
    [docs/rules/run.md](docs/rules/run.md), before/after pictures in
    [docs/mockups/retro/step22/](docs/mockups/retro/step22/).
    Left over: the Settings, result, and champion helmets are still the
    smoothed sprite (only the menu's is whole-pixel art); the Settings name
    field opens focused, so its caret blink wakes a frame every 530 ms; a help
    bar line too long for the bar still scrolls.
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
    upgrade look, coach pairs sharing a coach
    (whatever the reskin, steps 18-22, did not already cover).
28. [ ] More content: plays and schemes, coach upgrades, group upgrades,
    saving AP between shops.
29. [ ] Release prep: Steam Cloud and the remaining small decisions.
30. [ ] Player-vs-player: saved team snapshots played by the AI, a shared
    store, and matching by week and strength (needs the final AI from steps
    13-23).

## Player redesign

- [ ] Balance follow-up for the least frequent rare perks (proposal §8): Kick
  Rush (D5), Range Denial (S6), Pass Pro (O1), Fall Forward (R6), and Hold the
  Front (D1). Revisit after human playtesting; values are unchanged.
- [ ] Playtest the end-of-drive hand reset with Draw bonus cards, Hold the
  Front, Outlet Repeat, and Fit & Shed, whose extra cards now last one drive.
- [ ] Decide whether the AI should read Read Keys during a Green Dog swap too
  (the human's Green Dog panel already shows the revealed hand) and whether the
  Easy AI should keep using the estimate rule for Green Dog.
- [ ] Revisit shop upgrade balance (stat upgrade sizes and costs) in Project
  plan step 23. The AI offsets were retuned with AI shopping (see Planned
  features).

## Later game systems

- [ ] Design and implement group/all-position and synergy player upgrades;
  these are deferred beyond the individual-player catalog.
- [ ] Steam Cloud: configure Steamworks Auto-Cloud for the app-data folder's
  `profile.json`, `run.json`, and `run.backup.json` on each OS, and decide on
  cloud-conflict UI. Multiple save slots are out of scope for now.
- [ ] Player-draft prospect skin tones are cosmetic UI picks, not saved; a run
  restored mid-draft re-rolls them for the current offer (drafted players keep
  their saved appearance).
- [ ] Drafted players keep the jersey colors chosen at draft time; a profile
  color edit while a run is saved recolors the UI theme on resume but not
  those saved appearances. Decide whether saved runs should follow the profile.
- [ ] AI team follow-ups: (done: with AI shopping each team is rebuilt from its
  own seed, so a playoff rematch is the same team with more weeks of shopping.)
  Decide whether a profile color edit mid-run should
  redraw clashing rivals (the draw only checks the color at run start), and
  whether the bracket should mark playoff rematches. Runs migrated from save
  format 3 get a fixed legacy draw, so their already-played games show that
  draw's rivals in the season tracker.
- [ ] Shop polish ideas: number-key shortcuts for shop cards, and a live-app
  pass on hover timing and keyboard flow (verified headless so far).
- [ ] Let the in-match Depth Chart open the shop's player popup (step 11 follow-up).
- [ ] The AI's last-chance kick reads only its own cards and Hurry-Up Captain, so a rival's
  Keep It Inbounds or an intercepted Hurry-Up pass can still run out its clock (step 16).
- [ ] Match screen polish ideas: on-card number-key hints, a play-log filter
  by drive or team, and an optional playback-speed setting.
- [ ] Expand the coach-upgrade catalog and tune its provisional costs and
  effect magnitudes through balance measurement and playtesting.
- [ ] Expand the play/scheme catalog toward 100+ named ideas without changing
  the six-family invariants.
- [ ] Design future player synergies and AP-saving actions. Unspent AP
  currently expires at the end of each shop visit.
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
- [ ] Smaller UI issues: two of three coach pairs share a coach; temporary and
  permanent upgrades look alike apart from a small icon; no halftime moment beyond the
  drive result box's HALFTIME. (Done: the "Hands & piles update after replay" notice is
  gone; a rival drive now ends in a drive chart and result box; result-screen stat bars
  use team colors only, step 22.)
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

- [ ] Watch whether Hard still feels distinct now that its offense is blind;
  revisit only after human playtests.

## Planned features (2026-11-27)

- [ ] Transfer follow-ups: (AI rivals now sign Transfers in their simulated
  shopping; the old `transfers=` hook is retired.) Push the
  Pile is the weakest Very Rare perk with AI-style decks (try 5 yards if
  playtests find it invisible); Second Gear's 8 yards, Push the Pile's 4, and
  Angle Tackle's 10 are provisional; three Transfers swing a Standard game
  strongly, so revisit +10% / +20% in difficulty tuning (step 23).
- [ ] AI shopping follow-ups for difficulty tuning (step 23): the dials are the
  power offsets and their week-1 values and ramp (`football_ai.py`), the policy thresholds, horizons, Next Day
  caps, Easy's random-pick and stop chances, and `BONUS_CARD_VALUE_WEIGHT`
  (`football_ai_shop.py`); Easy never opens coach slots; snaps drop a few per game because rivals play bonus
  cards (10 s each); the measure is `measure_football_balance.py --season`.
  Do not ease difficulty from sims alone (a human playtester beat them).
- [ ] Follow-ups from the rebalance: Option / Spread is weakest at the Option
  family and Pro Style strongest at it while its perk rewards passes (proposal
  decision 8, revisit in difficulty tuning); offense and defense positions no
  longer mirror one-to-one (Toss Run, Screen, and Play-Action use their own
  defense pairs), so the coach cards' fixed position order no longer lines up
  partners for every family; the 12 new cards have text-only descriptions and
  reuse the pair tiles.
