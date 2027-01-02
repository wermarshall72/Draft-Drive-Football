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
    (pictures 12-16 in step21/; Green Dog was removed in step 22G).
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

New content and the Bye Week fix (agreed 2026-12-12): the user found today's
plays, perks, and upgrades bland and partners confusing. Brainstormed from
Magic: The Gathering, Star Wars Unlimited, Slay the Spire, and Super Auto Pets;
every picked card, value, rarity, and decision is in
[docs/content-ideas.md](docs/content-ideas.md). It comes before the retune so
step 23 tunes and playtests the final content once. Each step is its own
prompt with a question round first, and covers the engine rule, card and perk
text, the rules file, How to Play where it teaches the idea, the AI using and
buying it, the blind estimate for plays, the secret-defense rule for calls,
tests, and a real-window check. Values are first guesses; step 23 tunes them.
22A. [x] Bye Week waits for Finish Shop (small; done 2026-12-12). Buying it
    locks it in and you keep shopping (Next Day included); the header box turns
    gray ("WEEK 07 · BYE WEEK" over "NEXT SHOP: WEEK 08"), the tracker marks the
    week as a bye, the hint reads "UNSPENT AP IS LOST WHEN YOU FINISH", and the
    main button "FINISH SHOP / SKIP TO WEEK 8" (or "SKIP TO PLAYOFFS"). Finish
    records the BYE (no win or loss; pending next-match upgrades stay; unspent
    AP is lost) and shows the BYE WEEK result screen, whose OPEN NEXT WEEK SHOP
    opens the next shop; a week-10 bye keeps the REGULAR SEASON COMPLETE screen
    and the bracket. "Bye pending" is derived (Bye Week owned, no week skipped),
    so no save-format change. The footer's FINISH button is 64 px wider (the
    note spot 64 px narrower) so the longest label fits the pixel font.
    Rules in [docs/rules/shop.md](docs/rules/shop.md),
    [docs/rules/run.md](docs/rules/run.md), and
    [docs/rules/screens.md](docs/rules/screens.md). Left over: none.
22B. [x] Remove partner players (large). Done 2026-12-12. The +10%
    partnership power is gone for both teams (no compensation; step 23
    retunes), as are `partner_position` and `partner_required`: an explicit
    `specialist` marker on each player type now drives Rare Transfers, the
    Transfer catalog, and the Basic/specialist checks. The engine never checked
    that a partner was present (each "WITH" perk already fired on the one play
    family the pair shares), so the 19 former partner perks keep their values
    and limits: a seeded measurement fired each about as often with the old
    partner a Basic player as before. Every partner line and the "WITH X" tag
    are gone from the draft, Depth Chart, player popup, inspect panels,
    Transfer cards, match perks, and How to Play; the draft perk box moved up
    into the freed space. The AI draft keeps only coach and deck fit. Saves
    load unchanged (no schema bump; old mid-draft and mid-match payloads are
    test fixtures). Rules in [docs/rules/perks.md](docs/rules/perks.md) and
    [docs/rules/ai.md](docs/rules/ai.md). Left over: step 23 retunes power
    without the +10%; 22C can replace any perk that still reads badly.
22C. [x] Replace the hardest-to-read player perks (2026-12-12). Rank
    today's perks by how hard they are to read; the user picked Silent Count,
    Shot Setup, Keep Read, Hot Route, Hold the Front, Bait & Jump, and Force &
    Fold. The 7 new in-game perks replace them on those player types (IDs
    kept, names changed), with base stats to match. Done: Closer (Clutch
    Passer), Wakes Up Late (Slow Starter), Momentum (Momentum Back), Decoy
    (Decoy Receiver), Fresh Legs (Sprint Rusher), Inspire (Captain Corner),
    and Sideline Help (Coaching Corner, base power about 6 below the other
    CBs) are plain power bonuses in `estimate_perk_inputs`; the old mechanics
    (the charge limit, Keep Read's protection, Hot Route's swap, Hold the
    Front's kept card, Force & Fold's extra stop) are gone. Fresh Legs,
    Inspire, and Sideline Help are call-keyed and hidden on the rival; the
    blind estimate treats defenders as rested. The AI drafts them by family
    fit and values Rare Transfers by `PERK_POWER`. Save format 12 drops the
    removed kinds from saved activations and renames old type names. Greedy
    stand-in win rates (40 runs, same seeds) before -> after: Easy 0.698 ->
    0.665, Standard 0.535 -> 0.519, Hard 0.456 -> 0.440 (within about 1.5
    standard errors). Rules in [docs/rules/perks.md](docs/rules/perks.md).
    Left over: step 23 tunes the new values (first guesses: +5/-3/+1 up to
    +5/+5/+5/+2/+3) and the `PERK_POWER` worths; Inspire and Decoy fire most
    (about 27 and 19 times a carrying game).
22D. [x] Easy card cycles: 36 new plays and defense calls (large, repetitive).
    One for each family: later downs, two-minute, red-zone, and comeback
    plays; strong early in the drive and 3rd-down calls. Done: rules in
    [docs/rules/plays.md](docs/rules/plays.md) and
    [docs/rules/defense.md](docs/rules/defense.md); no save change. Renamed to fit:
    Third-Down Play Fake, Third-Down Jump, Comeback Play Fake.
22E. [x] Medium card cycles: 30 new plays and defense calls (large; after
    22D). Grows each time you run it; punishes repeats, stays up, stronger
    when they convert, and tires the rival calls. Done: Staple plays and
    Scouted / Iron / Grudge / Grind calls, rules in
    [docs/rules/plays.md](docs/rules/plays.md),
    [docs/rules/defense.md](docs/rules/defense.md), and
    [docs/rules/energy.md](docs/rules/energy.md); counts rebuilt from events, no
    save change. Left over for step 23: the AI's first-guess shares
    (`AI_FIRST_DOWN_SHARE`, `AI_REPEAT_SHARE`, `AI_GROWS_RUNS`), and Grind's
    strength (about 1.6 yards a snap by the AI's model, far above the Rare calls).
22F. [x] Coach upgrades (medium). Done: Huddle Up and Option Fit Clinic
    removed; seven added (Halftime Adjustments, Go-For-It Coach, Next Man Up,
    Deep Rotation, Multiple Looks, Identity Offense, Identity Defense), 23 in
    all (9 Uncommon, 13 Rare, 1 Very Rare). Rules in
    [docs/rules/shop.md](docs/rules/shop.md),
    [docs/rules/energy.md](docs/rules/energy.md), and
    [docs/rules/plays.md](docs/rules/plays.md); save format 13 drops the two
    removed upgrades. Left over for step 23: the values (+5 power, +2 yards,
    75%, +1 up to +5, 6 copies) and the rivals' first-guess worths
    (`HALFTIME_TRAIL_CHANCE`, `FOURTH_DOWN_PLAYS_PER_GAME`, `FLOOR_DRIVE_SNAPS`,
    `RIVAL_RUN_SHARE`).
22G. [x] Run-long perks and card upgrades (large). Done 2026-12-13: Hot Hand
    (Hot Hand QB, replacing Mesh Read; +2 QB power per TD he was in on, for
    that game only) and Grows Each Week (Late Bloomer, replacing Green Dog;
    +1 power after every game played, saved), plus Power Upgrade (Rare, 3 AP)
    and No-Tire Upgrade (Very Rare, 4 AP), one item each for any play or call
    copy, sold in Plays & Schemes and picked in the Playbook. Rules in
    [docs/rules/perks.md](docs/rules/perks.md),
    [docs/rules/cards-and-hands.md](docs/rules/cards-and-hands.md),
    [docs/rules/energy.md](docs/rules/energy.md), and
    [docs/rules/shop.md](docs/rules/shop.md); save format 14. Left over for
    step 23: the values (+2 a TD, +1 a game, Late Bloomer's −6 start, +3,
    4% / 2%, 3 / 4 AP) and the rivals' first guesses (Hot Hand's
    `PERK_POWER` 1.5, `NO_TIRE_POWER_EQUIVALENT` 1.5).
22D and 22F depend on nothing else and could run in parallel sessions.

Steps 22H-22N come from the user's Balatro feedback (decided 2026-12-22). Mockups of the
shop: [docs/mockups/balatro/](docs/mockups/balatro/). Values are first guesses for step 23.

22H. [x] One card per play type (large). Done 2026-12-22. One plain play and one plain
    defense call per family, on today's starting card IDs, bought again and
    again (Common, 2 AP): Toss Run 6.7 yds / 22 s, Read Option 6.8 / 22,
    Inside Run 6.2 / 21, Screen Pass 6.2 / 23, Play-Action Pass 8.0 / 30,
    Deep Pass 12.2 / 32; Edge Force, QB Spy, Run Fit, Screen Read,
    Play-Action Read, Deep Coverage. The other 48 plain variants go.
    - The 66 cycle cards (22D, 22E) stay as special versions of those cards,
      like Balatro's special playing cards: bought whole, added to the deck,
      one built-in effect each, same IDs, rarity, and 2 AP. They are named
      for their family, with the effect as a tag (TOSS RUN, LAST 2:00).
      Power and No-Tire Upgrades still stack on any copy.
    - Grows counts only its own copy's runs.
    - Every defense call costs its defenders a quarter bar, effect or not.
    - Old saves: a removed variant becomes its family's plain card.
    - Shop odds, every section: each unlocked item is equally likely, from
      one table of per-item rarity weights (all 1) that can be changed without
      touching the code. Transfers count once per position and rarity.
    - Rules in [docs/rules/plays.md](docs/rules/plays.md),
      [docs/rules/defense.md](docs/rules/defense.md),
      [docs/rules/energy.md](docs/rules/energy.md),
      [docs/rules/cards-and-hands.md](docs/rules/cards-and-hands.md), and
      [docs/rules/shop.md](docs/rules/shop.md#odds-plan-step-22h); save format 15;
      measurements in [docs/plan-history.md](docs/plan-history.md#plan-step-22h-2026-12-22).
    - Left over for step 23: bonus and energy cards are 10% of Plays & Schemes offers
      (they were 36-40%), so about 1.5 are played a game instead of 5 and TIRED players are
      more common; Easy rivals fall behind late (the greedy stand-in wins 92% in weeks
      11-13) while Hard held; the rarity weights (all 1); and the rivals' first guess
      `NO_TIRE_CALL_POWER_EQUIVALENT` (0.75).
22I. [x] Saving AP (small; done 2026-12-22). Unspent AP carries over, any amount, no
    interest. Next Day costs 1, 2, 3... AP and starts at 1 again each shop; the new
    price flashes. Rivals' simulated shops follow the same rules, and Hard saves on
    purpose. Rules in [docs/rules/shop.md](docs/rules/shop.md#a-visit) and
    [docs/rules/ai.md](docs/rules/ai.md#shopping-footballaishoppolicy); measurements in
    [docs/plan-history.md](docs/plan-history.md#plan-step-22i-2026-12-22).
    - Left over for step 23: Hard is clearly stronger (the greedy stand-in wins 40%, was
      48%; 34% in weeks 11-13, was 45%); its dials are `HARD_SAVE_VALUE` and
      `HARD_SAVE_LIMIT`. Easy ends a season holding about 60 AP it never spends.
22J. [x] New look and card art on every screen (large; done 2026-12-22). Dark gray boxes,
    still turf, buttons colored by job, team colors only where they belong, X's and O's
    card art, variant symbols, and hover boxes. Rules:
    [screens.md](docs/rules/screens.md), [match-screen.md](docs/rules/match-screen.md);
    details in [plan-history.md](docs/plan-history.md).
22K. [x] TEAM and PLAYBOOK shop (large; done 2026-12-22). Decided 2026-12-22;
    mockups in [docs/mockups/balatro/](docs/mockups/balatro/): `shop-22k.png`
    (layout), `coach-pictures.png` (art, drawn by `coach_art.py`).
    - Two sections of 4 slots; slot 5 costs 4 AP, slot 6 costs 5 AP. TEAM mixes
      player upgrades, coaches, Transfers, Sponsor, and Bye Week; every item is
      equally likely.
    - 21 coaches that work for the whole team, each with its own picture, from
      week 1. Own at most 5; sell for half (rounded down) with two clicks.
      Common and Uncommon 3 AP, Rare 4, Very Rare 6. New: Special Teams Coach,
      Balanced Attack, Keep the Chains, Small Playbook, War Chest, Win Streak,
      Coach of the Year. Gone: Booster Club Drive, Facilities Fund, Rhythm
      Install, Disguise Package, and the four kicking ones (merged).
    - PLAYBOOK gets four Payday cards (Uncommon, 2 AP): 1 AP per 2 matching owned
      cards, at once.
    - Sponsor (Rare, 4 AP): the shop picks a player, who earns +1 AP every
      later shop. One per player, no total limit; lost to a Transfer.
    - Bye Week is a one-time TEAM card and takes no coach spot.
    - Fix the AP box: its next-shop AP line runs over the gold frame.
    - Rules in [docs/rules/shop.md](docs/rules/shop.md#coaches); save format 16; measurements
      in [docs/plan-history.md](docs/plan-history.md#plan-step-22k-2026-12-22).
    - Left over for step 23: player upgrades are 83% of TEAM offers, so coaches (9%) and
      Sponsors (0.4%) are rare; Coach of the Year, War Chest, and Win Streak at their
      caps are the strongest coaches, and Small Playbook is on from the first match.
22L. [x] Movement (medium; done 2026-12-23). The user's choices of 2026-12-23
    replaced the older idea (letters bobbing, cards drifting); mockup
    [motion-22l.html](docs/mockups/balatro/motion-22l.html), designs "Ball flyover",
    "Ripple now and then", and "In the top bar".
    - A spiraling football flies across the SHOP sign every 8 seconds and its bulbs flash.
    - Shop cards, coach pairs, draft candidates, and the match hand ripple every 6 seconds;
      the selected card eases up and down.
    - A new week's shop opens in the top bar in 2 seconds: last result, new week, next
      opponent. Any click or key finishes it and still counts.
    - Other screens' titles flip in once, then stay still. No off switch.
    - Rules in [screens.md](docs/rules/screens.md#movement); details in
      [plan-history.md](docs/plan-history.md#plan-step-22l-2026-12-23).
22M. [x] Match popups (medium; done 2026-12-23). The user's choices from the mockup
    [popups-22m.html](docs/mockups/balatro/popups-22m.html): yards "B. Scoreboard plate",
    "Across the field" for touchdowns only, perks with "Player picture".
    - A plate flips open over the play's arrow with its result (run red, pass blue, turnovers
      orange); every touchdown opens the TOUCHDOWN! banner.
    - The box under the field leads with the play's name and shows a badge for each perk
      that affected the play, never one that would reveal the rival's defense call.
    - PAUSE [P] beside the replay's SKIP; an open perk's rules hold the replay too.
    - After the user's first test: a replay never says how long the rival's drive will be;
      and fixes to the 2:00 warning's timing, half-ending kickoffs, and tags that covered
      things.
    - After the second: a perk shows only on its own play (badges kept between plays looked
      active on all of them), that play lasts 2 seconds in a replay, and the perk closest to
      the result is also named on the plate.
    - After the third: plays whose only perks add power stay at 1 second with a plain plate.
    - Display only. Rules in [match-screen.md](docs/rules/match-screen.md); details in
      [plan-history.md](docs/plan-history.md#plan-step-22m-2026-12-23).
22N. [x] Collection (done 2026-12-23). COLLECTION in the pause menu and on the home screen
    shows every play, defense call, card, player, coach, and upgrade.
    - Each has its picture, rarity, price, and first week, a short plain sentence, and
      the exact rules under it. All visible from the start.
    - During a run a gold mark shows what the player has now.
    - Display only; no save change. Rules in [screens.md](docs/rules/screens.md#the-collection);
      details in [plan-history.md](docs/plan-history.md#plan-step-22n-2026-12-23).

Strategy redesign (agreed 2026-12-23): coaches and players point to a build, and the shop
completes it. Everything that changes is in
[docs/strategy-redesign.md](docs/strategy-redesign.md). Steps are whole numbers again; a letter
only splits one step into parts. **Old step numbers:** the retune was 23 (now 33), and old
24-30 are now 34-40. The finished steps above, code comments, and older docs still say
"step 23" for the retune.

Until step 33, numbers only need to be reasonable. Every step uses 5-10 word effects, updates
its rules files, and leaves a game that can be played from start to finish.

23. [x] Prove the four plays are fair, outside the game (done 2026-12-23). In a small
    simulation with no perks or coaches, all-run, all-pass, one-play, all-safe, all-risky, and
    mixed decks win 47.5-51.8% against a defense that calls evenly. Settings, tables, and what to
    carry over: [docs/four-play-fairness.md](docs/four-play-fairness.md).
    - Risky plays must gain about 1.5 yards more than safe ones; with equal averages, safe decks
      win 60%.
    - Decided: rivals learn more as difficulty rises. They pick their call at random, leaning
      toward the offense's habits by 25% on Easy, 50% on Standard, and 75% on Hard, and never
      always take the best guess (that costs one-play decks 12-16 points).
    - **(open)** One player leading every card wins 6%: how much steps 25-29 should help stars.
24. [x] Put the new plays in the game (done 2026-12-23).
    - 24A. [x] Rules (done 2026-12-23): 16 play cards and 16 call cards with leads, 8-card
      starting decks, lead-only power and energy, the three results; play setups and the repeat
      penalty removed; rivals play by the new rules; new save format. Every player perk (until
      step 25), every head coach perk (until 26), and Small Playbook are paused by
      `football_pauses.py`. Details in
      [plan-history.md](docs/plan-history.md#plan-step-24a-2026-12-23).
    - 24B. [x] Player stances (done 2026-12-23): new pictures for D-line, linebackers, and
      cornerbacks, so all eight positions look different everywhere; defense faces left. Details in
      [plan-history.md](docs/plan-history.md#plan-step-24b-2026-12-23).
    - 24C. [x] Card look (done 2026-12-23): the whole lead in front of the play's arrow on every
      card, tired leads, and the lead on the yards plate; the X's and O's are gone. Details in
      [plan-history.md](docs/plan-history.md#plan-step-24c-2026-12-23).
25. [x] Player perks (done 2026-12-24): 10 offense and 10 defense perks that work only on cards
    their player leads, any perk at any position; the new draft; perk + position names; Transfers
    with one or two perks; gold titles; new save format (older runs set aside). Values are starting
    points: [docs/player-perk-balance.md](docs/player-perk-balance.md). Details in
    [plan-history.md](docs/plan-history.md#plan-step-25-2026-12-24).
26. [x] Head coaches, first four (done 2026-12-24): Run Heavy, Many Plays, Takeaways, and Same Call,
    one rule each and no position or power bonus; pick one a side, then HIRE STAFF; random coaches
    for rivals; new save format (older runs set aside). Measured:
    [docs/head-coach-balance.md](docs/head-coach-balance.md). Details in
    [plan-history.md](docs/plan-history.md#plan-step-26-2026-12-24).
27. Moved: the playtest checkpoint now comes after step 32 (decided 2026-12-24).
28. [x] The rest of the head coaches (done 2026-12-24): eight a side, three random ones offered a side
    each run, and the rival's coaches shown in the shop and the match (Same Call and Many Calls
    only as SECRET). Measured: [docs/head-coach-balance.md](docs/head-coach-balance.md). Details in
    [plan-history.md](docs/plan-history.md#plan-step-28-2026-12-24).
29. [x] Shop for builds, in two parts (decided and done 2026-12-24).
    * [x] First (done 2026-12-24): Big Play % replaced volatility as the third player stat, and drafted
      players trade one stat for another, rolled fresh every run whatever the perk. Measured:
      [docs/big-play-balance.md](docs/big-play-balance.md). Details in
      [plan-history.md](docs/plan-history.md#plan-step-29-first-part-2026-12-24). For step 33: on offense,
      stamina is worth little unless one player leads most of the plays.
    * [x] Then the shop (done 2026-12-24): 17 new assistant coaches (nothing removed; four of them raise
      Big Play), 8 new special versions (COPIES, NEW PLAY, SAME LEAD, DRAWS; BALL HUNTER, SAME CALL,
      NEW CALL, GOAL LINE), and TEAM's first slot is always an assistant coach, clearly marked.
      Measured: [docs/shop-build-balance.md](docs/shop-build-balance.md). Details in
      [plan-history.md](docs/plan-history.md#plan-step-29-second-part-2026-12-24).
30. [x] Perk faces (decided and done 2026-12-25): drafted players wear no helmet. Each of the 20 perks has its own
    head, as different as in Guess Who (skin, hair, beard, glasses, jewelry), reused on every body, and its
    skin tone colors the arms. The user makes the heads from
    [prompts.md](docs/art-sources/perk-heads/prompts.md). They have the detail of the coach portraits, are big
    characters, and are all men. Only Transfers wear helmets, in the team's color: a silver stripe for
    Rare, a gold stripe and a gold star on the side for Very Rare.
    A rival defender must never show a perk's head: rival defense perks are secret. Every player
    picture then got the approved arcade look (smooth bodies, necks, and helmets). Details in
    [plan-history.md](docs/plan-history.md#plan-step-30-2026-12-25).
31. [x] Plain at a glance, in two parts.
    * [x] 31A (done 2026-12-25): one symbol per play, defenses named for the play they beat with a green
      and a red box, symbols after each rival play, NEXT GAME and WHOLE RUN symbols, and a picture section in
      How to Play. Details in [plan-history.md](docs/plan-history.md#plan-step-31a-2026-12-25).
    * [x] 31B (done 2026-12-26): the words and rules. Every effect has one line, a trigger tag and then
      what happens with its real number, the same on every screen, from the approved
      [step31-wording-draft.md](docs/step31-wording-draft.md). Details in
      [plan-history.md](docs/plan-history.md#plan-step-31b-2026-12-26).
    * [x] COPIES was misleading (it gives +1 yard for every four copies, not for each). It now says
      "START OF GAME: Every 4 copies you own gives +1 yard (max +3)".
32. [x] Smarter rivals (done 2026-12-27): every rival drafts, shops, and plays around its two head coaches,
    each with at least two secret plans; Easy's power lowered. Plans and measurements:
    [docs/rival-plans.md](docs/rival-plans.md). Details in [plan-history.md](docs/plan-history.md#plan-step-32-2026-12-27).
    The playtest (was step 27) was played 2026-12-27: better bones, but too confusing to play again.
    **Next, before step 33: the simpler game**, [docs/simpler-game.md](docs/simpler-game.md).
    * [x] New match only, as a separate PRACTICE MATCH (built 2026-12-27; rules in
          [practice-match.md](docs/rules/practice-match.md), details in
          [plan-history.md](docs/plan-history.md#practice-match-on-the-simpler-rules-2026-12-27)).
    * [x] The user played it (2026-12-27): it makes much more sense. Green boxes and matrices built from that feedback.
    * [x] The user played the green-box version, then the same match rebuilt in Godot (step 0, 2026-12-27), and **moved the game to Godot**.
    * [ ] Every step from here: [docs/simpler-game-plan.md](docs/simpler-game-plan.md), section 12.
    * [ ] Step 1, the rest of the match rules: built 2026-12-27. The user tried it, and stamina, SLOWED, and head coach names changed 2026-12-28; waiting for another try. Rules: [match.md](docs/rules/match.md). 1B (a real iPhone) waits until after the big playtest.
    * [x] Step 2, the run core (done 2026-12-29): draft, shop, rivals, season, playoffs, and saving, with no screens. Rules:
          [season.md](docs/rules/season.md). Details: [plan-history.md](docs/plan-history.md#rebuild-step-2-the-run-core-2026-12-29).
    * [x] A stamina upgrade is never offered to a player it can't help (step 2).
    * [ ] Assistant coaches have no art in the Godot match: a name and a symbol stand in.
    * [x] Step 3, balance: done 2026-12-29. Details:
          [plan-history.md](docs/plan-history.md#rebuild-step-3-balance-2026-12-29).
    * [x] Step 3B, smaller upgrades and equal rarities: done 2026-12-29. Details:
          [plan-history.md](docs/plan-history.md#rebuild-step-3b-smaller-upgrades-and-equal-rarities-2026-12-29).
    * [x] Step 4A, pictures of the shop, draft, coach pick, and result, picked 2026-12-29. Next: 4B (a playable run, and pictures of the missing screens), then 4C (those screens). Decisions: the plan's section 15.
          Details: [plan-history.md](docs/plan-history.md#rebuild-step-4a-pictures-of-the-main-screens-2026-12-29).
    * [x] Step 4B, a whole run to play, built 2026-12-29, not yet tried by the user. Details: [plan-history.md](docs/plan-history.md#rebuild-step-4b-a-run-you-can-play-2026-12-29).
    * [x] The missing screens' looks, picked 2026-12-30: `docs/mockups/godot/step4b/final/`.
    * [x] Step 4C, the last screens, the Collection, and settings: built 2026-12-31, **not yet tried by the user**. Details: [plan-history.md](docs/plan-history.md#rebuild-step-4c-the-last-screens-2026-12-31).
    * [x] The big playtest: played 2026-12-31. Much less confusing; the list of changes is in [playtest-2026-12-31.md](docs/playtest-2026-12-31.md).
    * [ ] Next: the rest of step 4D: 4D-2, the match layout (deck, discard pile, skinnier cards), and 4D-3. The user plays the next big playtest only when all of it is in (2027-01-02). Then step 5.
        * [x] 4D-1, who faces whom, stamina, bonuses that always show, and words: built 2026-12-31, **not yet tried by the user**. Details: [plan-history.md](docs/plan-history.md#rebuild-step-4d-1-who-faces-whom-stamina-and-words-2026-12-31).
        * [x] 4D-1B, stamina that matters: built 2027-01-01, **not yet tried by the user**. The target for what decides a play: power 50%, stamina 30%, big play (or turnover) 20%.
          Measured: offense 63, 30, 7; defense 43, 30, 27. Details: [plan-history.md](docs/plan-history.md#rebuild-step-4d-1b-stamina-that-matters-2027-01-01).
        * [ ] **One star defender beats a mix: left alone for now** (the user, 2027-01-02: playtest first). One leader faces every play, so a run that puts every defender's upgrade into one linebacker wins 28% of Standard titles, a mix 21%.
          The only fix tried that works: nobody leads two drives in a row (13% against 20%). Same Defense and Stubborn would then need new lines.
        * [x] **Big play on offense is worth 7% of the total, not 20%: decided, leave it** (the user, 2027-01-02). 20% was a ballpark, and how often big plays happen today is good.
        * [x] **Double Wear Down and Bruiser** (the user, 2027-01-02), to -20 and -40: built 2027-01-02. They add about 4 and 2, and 7 together. Standard titles are 24.5% (give or take 2.9), from 21%; the rivals were left alone.
          Details: [plan-history.md](docs/plan-history.md#rebuild-step-4d-1c-wear-down-and-bruiser-doubled-2027-01-02).
        * [ ] 4D-2, the shop and small fixes. 4D-3, sharper pictures.
        * [x] **The windows give the rival's scheme away** on about 9 first hands in 10, to someone who works the numbers out. Decided by the user 2027-01-01: leave them as they are. Measure with `godot/make/first_hand.sh`.
    * [ ] **Show the deck and the discard pile in the match** (the user, 2026-12-31), to keep the card game feel: how many cards are left in the deck, and which cards are in the
      discard pile, as the Python game did. After 4D-1, with pictures to pick from first. The rules already keep both piles (`draw` and `discard` in `godot/rules/match.gd`); nothing draws
      them. Every drive starts with the whole deck shuffled again. Never show the order of the deck.
        * **The look** (the user, 2026-12-31): a stack of card backs with the team's helmet on them and the number of cards left, and the discard pile beside it.
          Start from the Python game's piles ([picture](docs/mockups/balatro/step30/arcade-build/screen-match-hand-dark.png), `src/ui/football_match_piles.py`): a stack that gets
          thinner, the last played card face up, a big number under each, and a press that lists the pile. Its card back had the team's first letter; the helmet is
          `helmet()` in `godot/parts/screen_parts.gd`.
        * **The layout** (the user's [sketch](docs/mockups/godot/deck-layout-user-sketch.webp), 2026-12-31): bottom left, the deck and discard pile (orange), with the PLAYBOOK button
          under them. Bottom right, the two head coaches on top (pink) and all the assistant coaches below (blue). The hand moves a little left, so the coaches get more room than the piles.
        * **Skinnier cards** (the user, 2026-12-31): plays and schemes keep their height (326), with a slightly smaller picture and text, like the Python game's cards. At 1280 wide, four cards
          beside about 210 for the piles and 285 for the coaches leave about 173 each, from 236 today. In the match, use one width for 3 cards, 4 cards, and schemes.
          Check that the smallest words still read at 960x540 and on an iPhone.
        * **Defense has no deck, ever** (the user, 2026-12-31): the same four schemes every time, as now. The offense's piles stay on screen, and can be opened, while a scheme is picked.
        * CHALLENGE, now above PLAYBOOK, needs a place. Try the two side by side under the piles.
        * **One-time bonus cards come after this** (the user, 2026-12-31). The simpler game cut them, and only CHALLENGE is left, as a button.
    * [x] Step 4C, from the user's first try (2026-12-31): playbook cards look like the match's, and stamina is a number from 20 to 100 in place of "-0.5 BAR". Pictures: `docs/mockups/godot/step4c/`. Decisions: the plan's section 15.
    * [x] Step 4B, player stats match his play card everywhere.
    * [x] Step 4B, on an iPhone: SELL and CHALLENGE fixed.
    * [x] Step 4C, on an iPhone: the flag on CHALLENGE reads as a flag.
    * [ ] Rows of the shop's coaches (about 29 points) and the draft's list (about 31 to 35) can't reach Apple's 44 on an iPhone without a new layout; the nearest row is taken and a finger can slide. Judge on a real phone (step 1B). PAUSE is fixed.
    * [x] Step 4B, the shop's five animations.
    * [ ] Open: the first hand's windows prove the rival's scheme on about 60% of drives, all run long. Rivals whose defenders differ more would hide it better.
    * [ ] Open: in the playoffs a mix of upgrades wins more than any one kind (68, 61, 64% against about 57, 50, 45%). Look again after the big playtest.
    * [ ] Open: a Very Rare stamina upgrade helps no more than a Rare one, and buying plays rarely pays because they are only ever added to the deck. Look again after the big playtest.
    * [ ] Before step 8 (friends play), turn the playtest log off unless the player turns it on.
    * [ ] After the big playtest, change how hard each difficulty is in `LEVELS` (`godot/rules/rivals.gd`).
    * [ ] Idea (the user, 2026-12-29): make Remove One Card a permanent spot in the shop, or show it more often, so players can really shape their
      build. For now it is an ordinary offer at one price. Measure first: cutting 8 plain cards down to 4 adds about 10 points of wins (step 3).
    * [ ] A tutorial. Show one play side by side, its box and its turnover and big play chances moving together: a good scheme
          (higher), a bad scheme (lower), low stamina (lower), a better player (higher). The cards don't color this, so it teaches it.
33. [ ] Difficulty retune and playtests (was step 23). From step 29 ([docs/shop-build-balance.md](docs/shop-build-balance.md)):
    Same Call + Stubborn and Many Calls + Shapeshifter builds win 97-99%, 82-88% from their old items alone;
    4th Down and Big Hand have weak sets (47% and 54%).
    From step 32 ([docs/rival-plans.md](docs/rival-plans.md)): the greedy stand-in wins 76 / 48 / 41%. Standard's and Hard's
    power are untouched. The stand-ins shop without a plan, so a person who builds around their coaches should do
    better. Pass Wall rivals win most (about 62%) and Same Defense against short passes least (38%): look at
    both after the playtest.
    Known from 24A: Hard's mid-drive change drops
    one-play decks to 31-38%. Set every number from steps 23-32,
    re-measure, retune the rival offsets toward the greedy stand-in
    winning about 75 / 60 / 45%, then a full Standard and a full Hard run
    with the playtest log on ([docs/playtest-checklist.md](docs/playtest-checklist.md)).
    The second playtest won the title on Standard, so Standard likely needs
    to be harder.
    Open items it covers:
    - Shop odds for every item (decided 2026-12-23): the user first reviews a full
      list of what each section can offer (rarity, price, current chance), then sets
      how likely each appears; until then every item stays equally likely.
      Suggested start: each coach about 3 times as likely, Sponsors about 4% of
      TEAM offers. Set odds before retuning the rival offsets, and re-measure the
      strongest coaches with them.
    - Run length: revisit the 15-30 minute goal rather than cutting weeks,
      replays, or shops (decided 2026-12-06); the Hard log projects about
      70 active minutes for a 10-week run.
    - Mixing plays and sticking to one should both be able to win; look at the habit read
      before the power offsets.
    - Rivals have no fatigue logic on defense; revisit only if a rival
      visibly wilts. Since step 9 every team plays many bonus cards (about
      6-9 a game, mostly energy cards); decide whether that is too many
      (energy-card values, a per-deck limit) before retuning the offsets.
    - The 20 perks' values ([docs/player-perk-balance.md](docs/player-perk-balance.md)):
      Shapeshifter, Ball Hawk, Moneybags (56.4% at its cap), and
      Brick Wall are strongest; Iron Man, Clock Killer,
      Clutch, Stubborn, and Pickpocket weakest.
    - AI shopping dials, Transfer strength,
      playoff difficulty, whether Hard feels distinct, and the coach
      mismatches from the rebalance.
    - Test player: `test_run_save.py` pins the old Easy / Standard offsets
      because the random test driver rarely survives; a smarter driver would
      remove the pin. `summarize_playtest_log.py`'s 12-minute projection only
      fits pre-step-6 logs.
    - Card faces: the tooltip keeps "~" on its yards; long names on 72 px
      cards are squeezed to 75% width.
34. [ ] How to Play walkthrough, mockups first: pages with a picture of each
    screen, highlights, and NEXT buttons: coach pick, player draft, three
    shop pages (player upgrades, plays and schemes, coach upgrades), offense
    plays, bonus cards, defense calls, and special teams.
35. [ ] First-run coach tips: one-time tips in the first match, each at its
    moment (first tired player, first rival drive, first
    energy card, first rarity unlock...), dismissed once and remembered in
    the profile; they can point to the How to Play walkthrough. Covers
    habits, secret stops, lead players, tired players, and energy cards.
36. [ ] Audio: the looping song and sound effects, once the files exist.
37. [ ] Visual polish: halftime moment, temporary vs permanent
    upgrade look
    (whatever the reskin, steps 18-22, did not already cover).
38. [ ] More content: plays and schemes, coach upgrades, group upgrades
    (the brainstormed cards moved to steps 22A-22G, saving AP to 22I).
39. [ ] Release prep: Steam Cloud and the remaining small decisions.
40. [ ] Player-vs-player: saved team snapshots played by the AI, a shared
    store, and matching by week and strength (needs the final AI from steps
    24-33).

## Player redesign

- [ ] Playtest the end-of-drive hand reset with Draw bonus cards and Spark Plug, whose extra
  cards last one drive.
- [ ] Revisit shop upgrade balance (stat upgrade sizes and costs) in Project
  plan step 33. The AI offsets were retuned with AI shopping (see Planned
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
  the four-play design (step 24).
- [ ] Design future player synergies and AP-saving actions (unspent AP carries
  over since step 22I).
- [ ] Tune playoff difficulty (Project plan step 33). Each round adds +0.25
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

- [ ] Difficulty (Project plan step 33): a human playtester reached the
  playoffs on the first try while the old random-shopping sims rarely did, so
  sims understate real players. The current reference is the season-long
  Standard-shopping proxy (`measure_football_balance.py --season`): about 79% /
  66% / 51% wins per game against Easy / Standard / Hard. Don't retune from
  sims alone; consider a quick "try again" on the Fired screen.
- [ ] Smaller UI issues: temporary and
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
  step 33). A match now has about 64-72 offensive snaps between both teams
  (`--season`), so roughly 32-36 human calls, about 6 defensive calls, and
  the rival drive replays with their result boxes.

## Secret defense calls and the perk tray (2026-11-25)

- [ ] Watch whether Hard still feels distinct now that its offense is blind;
  revisit only after human playtests.

## Planned features (2026-11-27)

- [ ] Transfer follow-ups: (AI rivals now sign Transfers in their simulated
  shopping; the old `transfers=` hook is retired.) Three Transfers swing a Standard game
  strongly, so revisit +10% / +20% in difficulty tuning (step 33).
- [ ] AI shopping follow-ups for difficulty tuning (step 33): the dials are the
  power offsets and their week-1 values and ramp (`football_ai.py`), the policy thresholds, horizons, Next Day
  caps, Easy's random-pick and stop chances, and `BONUS_CARD_VALUE_WEIGHT`
  (`football_ai_shop.py`); Easy never opens coach slots; snaps drop a few per game because rivals play bonus
  cards (10 s each); the measure is `measure_football_balance.py --season`.
  Do not ease difficulty from sims alone (a human playtester beat them).
