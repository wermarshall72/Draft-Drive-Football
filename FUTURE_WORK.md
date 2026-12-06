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
7. [ ] Measure real run length (15-30 minute goal), then human playtests,
   then difficulty tuning. The open items it covers: the AI shopping dials
   and Transfer strength (Planned features), rare-perk and Very Rare perk
   values, playoff difficulty, whether Hard feels distinct, and the coach
   mismatches from the rebalance.
   - Measuring tools exist: the opt-in playtest log (Settings > RECORD
     PLAYTEST LOG), `scripts/summarize_playtest_log.py`, the sim baseline's
     match stats in `measure_football_balance.py --season`, and
     [docs/playtest-checklist.md](docs/playtest-checklist.md).
   - For the tuning prompt: the user's early impression (early weeks only,
     careful shop choices) is that offense is too easy in early weeks, with
     steady 6-14 yard gains rather than big plays and scoring on most drives.
     Confirm or rule it out with the playtest log first. The sim proxy in weeks
     1-3 scores on about 44% / 44% / 39% of drives against Easy / Standard /
     Hard, with about 40% of snaps gaining 6-14 yards.
   - [ ] Strategy proposal, approved 2026-11-29, building:
     [docs/strategy-proposal.md](docs/strategy-proposal.md) (decisions in its
     §18, build order in §16). The first full playtest (Standard, CHAMPION
     8-1, 59 active minutes, 1.9 s per play call, 62% vs 21% scoring drives)
     felt like "click the biggest number". Steps 1-4 are built (2026-12-04,
     not yet playtested; Standard-AI proxy, 40 seasons per difficulty):
     - Step 1, bigger swings: stopped plays lose yards far more often and
       stopped passes can be sacked; open plays gain a little extra. Stops on
       your own snaps stay secret (a sack is a plain loss); the WHY line names
       only a rival snap your call stopped ("RAN INTO YOUR CALL"); the game
       never says who "outmatched" whom. Alone: 80/69/56% -> 83/71/57% wins vs
       Easy/Standard/Hard (noise).
     - Step 2, habits: every rival leans its drive-start call toward your
       last 6 snaps (Easy barely, Hard strongly); only Hard may change its
       call mid-drive, once, right after your first down, silently (save
       format 10). No on-screen hints. Wins after steps 1-2: 81/71/53%.
     - Step 3, setups: the previous snap of the drive sets up the next call
       (run -> Play-Action, Play-Action -> Deep, Deep -> Screen, outside ->
       inside, inside -> outside) and repeating a family costs 1.5 yards per
       straight repeat, uncapped; shown only through accurate YDS LIVE. Rivals
       chain too, so scoring rose for both sides (proxy 6.44 -> 6.98 yards a
       snap; about 34 -> 38 combined points vs Standard); wins 82/68/55%.
       Retune in step 6 (setup sizes or the global offense dial).
     - Step 4, tired players (built, not playtested): per-player energy
       rebuilt from match events replaces the old team fatigue; basic defense
       calls cost a quarter; your players' energy shows as card bars, a "QB
       TIRED" tag, a tooltip line, and Depth Chart bars; rival snaps can say
       "THEIR RB TIRED". Wins 82.5/65.4/61.0% vs Easy/Standard/Hard (step 3:
       81.7/68.1/54.8%; Hard about 6 points easier, near the noise edge);
       proxy 6.88 yards a snap and 51.5% scoring drives vs Standard (step 3:
       6.98, 52.9%). Played cards with a TIRED contributor are rare in AI games
       (proxy 0.4-0.7%, rivals 0.3-2.5%): AIs mix their calls and each drive's
       +20 refills energy, so fatigue mostly bites a player who leans on one
       pair. Revisit in step 6 (cost, rest, or breather sizes; Hard's edge).
     - Four-bar energy and new cards (2026-12-05, built, not playtested;
       docs/card-energy-redesign-proposal.md): −1 bar a snap, −½ for the
       call's defenders (¼ basic), +½ resting, full every drive and half,
       stamina sets the power lost per bar; one card face everywhere, no card
       pictures. Measured (40 seasons each): wins 88.5/69.2/62.1% vs
       Easy/Standard/Hard (step 4: 82.5/65.4/61.0%); proxy 6.98 yards a snap
       and 52.9% scoring drives vs Standard (step 4: 6.88, 51.5%); a TIRED
       player is on 19-25% of played cards (step 4: under 3%). The rivals
       handle hard fatigue worse than the proxy; retune in step 6.
     - Step 5 (card traits) dropped 2026-12-05: every card keeps the repeat
       penalty.
     - Step 6 (built 2026-12-05, not playtested): 12-minute halves (about
       64 snaps a match for both teams, was about 80), overtime and the AI's
       late-Draw line scaled to 240 s, the greedy / mixer stand-ins in
       `measure_football_balance.py --season --proxy`, and rival power
       offsets retuned (held from week 3: Easy +3.75, Standard +0.5, Hard
       +0.25; was 0 / -1.5 / -2.5). Measured, 40 seasons each, wins vs Easy /
       Standard / Hard: greedy 74.6 / 59.8 / 45.4% (before the retune, with
       12-minute halves: 85.2 / 65.4 / 61.7%), mixer 76.0 / 56.7 / 47.3%,
       Standard-AI stand-in 77.1 / 57.9 / 46.3%. The mixer no longer beats the
       greedy stand-in: secret stops plus the rival's habit read leave little
       to gain from a simple mixing rule. Easy weeks 1-3 are about as hard as
       Standard's (61% vs 57%), because Easy's offset ramps steeply by week 3.
       Playtest before retuning further (human players beat the sims).
     - [ ] Open issues after steps 4-6 (2026-12-05), for the playtest:
       - Easy's early weeks: Easy weeks 1-3 play about as hard as Standard's;
         if the playtest agrees, slow Easy's ramp (a later full week or a
         lower week-2/3 value) rather than lowering its held +3.75.
       - Mixing barely pays: the mixer stand-in does no better than greedy.
         If players feel the same, look at the habit read or setup sizes
         before the power offsets.
       - The rivals ignore tiredness (no fatigue logic on Easy or any
         defense) and so tire more than the stand-in; the offsets now cover
         it. Revisit only if a rival visibly wilts.
       - Run length: 12-minute halves still leave a run above the 15-30 minute
         goal (shops alone take about 15 minutes); measure with the playtest
         log and decide on fewer weeks, faster replays, or faster shops.
       - Test player: the random test driver rarely survives deep into a
         season against the retuned rivals, so `test_run_save.py` pins the old
         Easy / Standard offsets. A smarter test driver would remove that pin.
       - `summarize_playtest_log.py`'s "12-minute halves" projection only fits
         logs recorded before step 6; drop or rework it once old logs go.
       - Card faces: the hand tooltip keeps "~" on its yards line while the
         card number has none; long names on 72 px cards are squeezed to 75%
         width. Check both read well in the playtest.
     - Dropped: the "STOPPED N TIMES" result line, the habit hints
       (last-6 ticks, keying warning, KEYED tag, reset lines, YDS LIVE
       keying, scouting LAST 6).
     - Next (decided 2026-12-06): the strategy build steps are done (5
       dropped). Playtest first: a full Standard run and a full Hard run with
       the playtest log on (docs/playtest-checklist.md); then decide the
       tutorial content, run length, and any retune from that report.
     - [ ] Teach habits, secret stops, setups and repeats, and tired players in
       a first-run tutorial (the user wants a training piece, not on-screen
       hints). Form (decided 2026-12-06): one-time coach tips in the first
       match, each shown at its moment (first repeat call, first tired player,
       first rival drive...), dismissed once and remembered in the profile;
       How to Play gets the same text. Build after the playtest.
     - Run length (decided 2026-12-06): revisit the 15-30 minute goal rather
       than cutting weeks, replays, or shops; set the new target after the
       playtest log shows the real length with 12-minute halves.
     Stand-ins: `measure_football_balance.py --season --proxy greedy|mixer|standard`
     (the throwaway prototype is deleted).
   - Bonus cards once per half (2026-11-29; rival discard shopping retuned
     2026-12-04). Each bonus-card copy can be played once per half (overtime
     is one half); a played copy stays in the discard pile, out of every
     reshuffle, until halftime, and a second copy of the same card is its own
     use. Goal: the human normally picks a defense call from at least two
     cards. Measured with seeded AI-vs-AI games, old rules (unlimited,
     trim-only hands) vs now: a Standard-shopping proxy vs shopping Standard
     rivals in weeks 3/7/11/13 (600 games each); and a week-4 proxy deck with
     one or two copies of a card added vs none (500 paired games per cell).
     - Plays: 22.1 -> 3.6 bonus-card plays a game between both teams (12.1 /
       10.0 -> 1.9 / 1.7 per team; most in one game 50 -> 11). Clock: 221 s
       (12.3% of the 1,800-second game) -> 36 s (2.0%). A copy is played 2.0
       times a game, two copies 4.0. Two Draw cards can no longer chain.
     - Defense calls (both teams): from two or more cards 77% -> 91.3%, from
       one card 12.0% -> 8.5%, from an empty hand 11.3% -> 0.2%; games with an
       empty-hand call 55% -> 1%. The proxy (the human's stand-in) picks from
       2+ cards on 91.5% of its calls (1 card 8.1%, empty 0.3%; 16% of games
       have a one-card call). Discards 12.9 -> 1.5 a game.
     - Ownership: rivals own 0.9 bonus cards (0.35 discard cards; 68% own
       none), down from 3.0 when every copy was valued fully.
     - Steps on the way, proxy calls from 2+ cards: per-copy rule with every
       copy valued fully 74%; discard value 1.0 with a discount for extra
       discards 86%; 0.5 91.5%. A one-per-type rule was 6.8% empty-hand calls.
     - Final margin from owning the card (one copy / two copies vs none; each
       +-1.4 points). Old: Offensive Draw -1.5 / -2.6, Defensive Draw -1.3 /
       -0.8, Opponent Discard -0.5 / -0.8, Offensive Draw & Discard -1.2 /
       -2.9, Defensive Draw & Discard -0.9 / -0.9. Now: -0.4 / +0.7, -0.2 /
       -0.7, +0.3 / +0.9, +0.3 / +0.0, +0.5 / -0.1. None is clearly helpful or
       harmful.
     - AI shop values (`football_ai_shop.py`): each copy is worth up to two
       plays a game (`bonus_plays_per_game`); each card already owned with the
       same effect (offensive draw, defensive draw, discard) divides the next
       one's share by 1 + that count (without it rivals stacked Draw cards: up
       to 14 in a deck, 46 plays in one game); `BONUS_CARD_VALUE_WEIGHT` 0.5 ->
       0.75; `OPPONENT_DISCARD_VALUE` 1.5 -> 0.5 yards, set by the two-card
       goal rather than the value model (which says about 2), so rivals rarely
       buy Opponent Discard and get discards mostly from the Draw & Discard
       cards.
     - AI timing (`FootballAI.choose_bonus_card`): discards as early in the
       half as possible while the opponent holds a call; Offensive Draw on 3rd
       down or inside the rival's 40; Defensive Draw when its own defense hand
       is short; any held Draw in the last 300 s of a half, or in overtime.
     - Watch: rivals now rarely play bonus cards at all (about 1.7 a game); if
       the cards feel like a human-only edge, raise the Draw values before the
       discard value. Bracket (C4) also lasts until halftime instead of the
       drive (its text says so; the perk spec in docs/player-perks-proposal.md
       still says "until its drive ends").
8. [ ] Audio: the looping song and sound effects, once the files exist.
9. [ ] Visual polish: halftime moment, temporary vs permanent
   upgrade look, result-screen bar colors, coach pairs sharing a coach.
10. [ ] More content: plays and schemes, coach upgrades, group upgrades,
    saving AP between shops.
11. [ ] Release prep: Steam Cloud and the remaining small decisions.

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
  under Project plan step 7.
- [ ] Playtest the end-of-drive hand reset with Draw bonus cards, Hold the
  Front, Outlet Repeat, and Fit & Shed, whose extra cards now last one drive.
- [ ] Decide whether the AI should read Read Keys during a Green Dog swap too
  (the human's Green Dog panel already shows the revealed hand) and whether the
  Easy AI should keep using the estimate rule for Green Dog.
- [x] Define and implement the approved Option / Spread fourth-down perk:
  +1 yard on a non-turnover run or completed pass when going for it. This value
  is provisional and should be revisited during balance work.
- [ ] Revisit shop upgrade balance (stat upgrade sizes and costs) in Project
  plan step 7. The AI offsets were retuned with AI shopping (see Planned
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
- [ ] Tune playoff difficulty (Project plan step 7). Each round adds +0.25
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

- [ ] Difficulty (Project plan step 7): a human playtester reached the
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
  step 7). A match now has about 64-72 offensive snaps between both teams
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
  strongly, so revisit +10% / +20% in difficulty tuning (step 7).
- [x] AI shopping parity ([docs/ai-shopping-proposal.md](docs/ai-shopping-proposal.md),
  approved and built, save format 9): each rival is rebuilt at match start from
  its own seeded draft plus a simulated shopping history through the real shop
  (shops before weeks 1..N-1), with Easy / Standard / Hard shopping policies
  and offsets that ease in from -1.0 / -0.5 / -1.0 in week 1 to 0 / -1.5 / -2.5 by
  week 3 (`difficulty_power_offset`); today's extra deck cards by difficulty and round
  are gone; rivals play the Draw and Discard cards they buy.
- [ ] AI shopping follow-ups for difficulty tuning (step 7): the dials are the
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
