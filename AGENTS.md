# Project Guidance

The short core: rules that apply to every change. Detailed rules live in
`docs/rules/`; read only the files your change touches.

## The game

* An offline-first football roguelike against local AI. Asynchronous player snapshots
  are a later goal. The desktop app (`python -m src.desktop`) is the main experience and
  the only client; Steam and a possible Apple app are long-term goals.
* A run: pick two head coaches (three random ones offered a side), draft eight players, then shop before each of ten weekly
  games and up to three playoff rounds. Three losses end it.
* Matches are interactive card games with real downs: the user chooses each offensive
  play, and one defensive scheme at the start of each defensive drive that stays active
  for the drive. The AI controls the side the user is not controlling.

## The move to Godot

* The game is moving to `godot/` (plan: [docs/simpler-game-plan.md](docs/simpler-game-plan.md)). **The Python game is frozen until step 5:** change
  nothing in `src/`, `tests/`, or `scripts/` unless the user asks for it by name. Rules below that name Python files, "energy", or "defense call" are the Python game's.
* The Godot match's rules: [docs/rules/match.md](docs/rules/match.md). The run around it: [docs/rules/season.md](docs/rules/season.md). What each view shows and where things are: [godot/VIEWS.md](godot/VIEWS.md).
* Every coach, perk, card, and upgrade is a row in `godot/rules/perks.gd`, never code of its own. Its rarity is in `shop_items.gd`, which has one price for each kind of item, never for one item or rarity. `godot/rules/` knows nothing about the screen.
* The defender who leads the drive's scheme faces every play of that drive and tires on each; the other three rest. Stamina left is counted in parts of 960 (`PlayRules.FULL`), a percent only on a screen.
* A card is a play or a special card (Challenge); `Perks.is_play` is the one place that says which. Nothing that counts plays counts a special card. No screen shows which cards are left in the deck or their order.
* The rival's scheme, who leads it, and his power and stamina are never shown, named, logged, or hinted at there either.
* Its words: WINDOW, INCOMPLETION, SCHEME, STAMINA. Stamina is a rating, higher is better, the same for offense and defense; a player's four bars are how much he has left. No line talks about parts of a bar.
* Checks, when only `godot/` and docs change (they replace the Python suite):
  * `godot/make/check_rules.sh` (about a minute) after every change.
  * `godot/make/pictures.sh`, `step_pictures.sh`, and `screen_pictures.sh` after a change to what is drawn. Look at the pictures.
  * `godot/tests/play_window.gd`, by mouse and by touch, and `godot/make/play_runs.sh` (whole runs and every screen, about a minute and a half, best run alone) after a change to input, movement, or a screen.
  * Never run the game or a test without `DRAFT_DRIVE_SAVE_FOLDER` set to a temporary folder: the user's own run is in the real one.

## Before touching X, read Y

| Before touching | Read |
|---|---|
| Halves, clock, 2:00 warning, tries, coin toss, overtime | [docs/rules/match-flow.md](docs/rules/match-flow.md) |
| The four plays and their leads, stops, resolution, sacks, estimates (YDS LIVE) | [docs/rules/plays.md](docs/rules/plays.md) |
| Defense calls, what is hidden or shown, rival habits | [docs/rules/defense.md](docs/rules/defense.md) |
| Tired players, stamina, energy bars | [docs/rules/energy.md](docs/rules/energy.md) |
| Decks, hands, bonus cards, energy cards | [docs/rules/cards-and-hands.md](docs/rules/cards-and-hands.md) |
| Punts, field goals, early kicks, AI kicking, Challenge | [docs/rules/kicks.md](docs/rules/kicks.md) |
| Roster, draft, player perks, Transfers | [docs/rules/perks.md](docs/rules/perks.md) |
| Shop, rarity unlocks, coaches, Sponsors, Payday cards, Bye Week | [docs/rules/shop.md](docs/rules/shop.md) |
| AI difficulty, rival building and shopping | [docs/rules/ai.md](docs/rules/ai.md) |
| Schedule, playoffs, rival teams, the champion screen | [docs/rules/run.md](docs/rules/run.md) |
| Card faces, rival drive box, replays, perk tray | [docs/rules/match-screen.md](docs/rules/match-screen.md) |
| Any drawing or menu: styles, redraw rules, pause, tips | [docs/rules/screens.md](docs/rules/screens.md) |
| The Godot match: plays, items, stats, coin toss, Challenge | [docs/rules/match.md](docs/rules/match.md) |
| The Godot run: draft, shop, rivals, season, playoffs, saving | [docs/rules/season.md](docs/rules/season.md) |
| The practice match (its own simpler rules) | [docs/rules/practice-match.md](docs/rules/practice-match.md) |
| A new save format, or the playtest log | [docs/rules/saves.md](docs/rules/saves.md) |

When a rule changes, update its rules file in the same change. Proposal docs in `docs/`
are history: the rules files win where they differ.

Other docs: [SYSTEM_MAP.md](SYSTEM_MAP.md) says where the code is.
[FUTURE_WORK.md](FUTURE_WORK.md) holds deferred work and open decisions; update it when
work is completed or the design changes. [docs/plan-history.md](docs/plan-history.md)
records finished steps (read only when you need the past).

## Rules for every change

### The defense call is secret

* The human never sees the AI's defense call or its family anywhere: field, strip, hand,
  tooltips, callouts, Play Log, or replays. The strip says only "<RIVAL> SET THEIR
  DEFENSE" / "THEIR SCHEME IS HIDDEN"; a card tooltip ends "Rival call: secret". Whether
  the AI's call gave the human's play a big stop, a small stop, or nothing is secret too.
* Previews and every AI offensive choice are blind: they never read the opposing
  `current_drive_defensive_scheme`. The human's previews use `calculate_preview_play_estimate`, which also
  ignores what defense the rival built; the AI uses `calculate_blind_play_estimate`. Only resolution uses the real call.
* A rival's plans (`football_rival_plans.py`) are secret too: no screen, save, or log names or hints at one.
* `scheme_keyed_defense` in `football_perk_context.py` classifies the perks whose firing
  would reveal the call: every rival defense perk, since each works only for the player leading
  the call. Never name or hint at one, nor at a rival's Same Defense or New Defense head
  coach: both show only as "SECRET" ("Their defense coach is secret."), exactly alike, and only the real
  play uses them. A rival's other head coaches are named and count in previews. Two effects can't be hidden and are deliberate exceptions:
  Bruiser drains the human's energy, and Pickpocket shows only "YOU DISCARD A CARD".
* Nothing about rival habits or Hard's mid-drive change is shown. Details:
  [docs/rules/defense.md](docs/rules/defense.md).

### Player-facing wording

* A defense is named for the play it beats: "DEEP PASS DEFENSE", never "STOPS DEEP PASS" or
  "STOP DEEP PASS" as a name. In sentences it "stops" that play, and a countered play is
  "stopped"/"STOPPED" (perk and coach wording too).
  Never show "counters"/"countered". The idea everywhere: your defense picks one play to
  stop. Call it exactly and it's stopped (a big stop, "STOPPED"); get only run or pass right
  and it's slowed (a small stop, "SLOWED"); get neither and it's open.
* Each play has one symbol everywhere: Inside Run hammer, Outside Run lightning bolt, Short Pass
  target, Deep Pass rocket; its defense shows the same symbol in a white shield
  (`play_symbols.py`). Runs are red, passes blue: the Python game's rule. In Godot everything on offense is red and everything on defense blue.
* A player upgrade's length is always its symbol, color, and words: gold hourglass NEXT GAME, blue
  up arrow WHOLE RUN (`upgrade_symbols.py`).
* A player's name is perk + position ("BULLDOZER RB"); with two perks, "DUAL-THREAT RB". New text
  calls shop coach upgrades "assistant coaches".
* Every coach, perk, card, and service has **one line** with its real number, the same on every
  screen: a trigger, then what happens ("RUN: +2 yards"). The approved lines are in
  [docs/step31-wording-draft.md](docs/step31-wording-draft.md); their one source is
  `src/engine/football_effect_lines.py`, which reads the numbers from the engine. Never write a second,
  shorter, or longer version, and never cut a line with "...": wrap it or make room.
* Only the triggers in `TRIGGERS` exist, and each means one thing in the words and in the engine. A
  trigger is a small tag (`effect_tags.py`): gold everywhere, but in a match gray while its effect
  doesn't count on this play. The answer comes from the engine (`football_effect_live.py`), never a second
  copy of the rule, and a tag that depends on something hidden stays gray.
* Yards are whole. Power is whole points, never a percent (the one exception: "keep 75% power"); 6 power
  is worth about 1 yard, said once, in How to Play.
* A play card shows its play type and its lead. Football names ("Toss Run") appear only in the
  hover box and the Collection.
* Say "defense call" where a label or prompt names a defensive scheme. Approved
  exceptions: "THEIR SCHEME IS HIDDEN", and the offense tip says their scheme is hidden.
* The schedule slot is a week (`WEEK 07`, `WK7`, "shop before week 8"). "Game" means a
  single match ("N GAMES PLAYED", "NO GAME PLAYED").
* "Energy" is a player's four bars ("+2 energy"); "stamina" is only the stat. Never mix them.
* Card names are always plain text, never with a stat icon.
* Code names stay unchanged (`counters`, `scheme_matches_play`, `game_number`, enums).

### Code

* Engine randomness is seeded and each stream is separate: never draw from a stream that
  isn't yours, and never seed from Python's `hash`.
* Keep card IDs, copy IDs, and team ids stable; saves store them.
* Keep UI and framework dependencies out of `src/engine/`.
* UI style values live only in `src/ui/style.py`, and drawing that changes without input
  must ask `src/ui/frame_clock.py` for frames
  ([docs/rules/screens.md](docs/rules/screens.md)).

## Saving and files

* Exactly one active run is saved, as `run.json` (plus `run.backup.json`, the previous
  good save) beside `profile.json` in the OS app-data folder named by `APP_DATA_NAME` in
  `src/persistence/paths.py` (`DDF_DATA_DIR` overrides it). The desktop saves after every
  successful decision, on Return to Menu, and on quit; ended (FIRED/ELIMINATED/CHAMPION)
  and quit runs delete the save.
* Every file the game writes (profile, run save, settings, playtest logs) lives in the
  app-data folder. Nothing writes inside the install or project folder, which Steam and
  Mac App Store installs make read-only. Resolve these paths when used, never at import.
* Engine objects own their format via `to_save_data`/`from_save_data`: stable IDs and enum
  `.value`s only, exact `random.Random` states, and every attribute that affects play
  (audit new `__init__` attributes and save or document them). A restored run must
  continue identically to an uninterrupted one. Unknown IDs raise `UnsupportedSave`.
* The file is a versioned, checksummed JSON envelope. Any payload change bumps
  `CURRENT_SCHEMA_VERSION` and adds a dict-only `N -> N+1` step to
  `src/persistence/migrations.py` with a test.
* Never load or overwrite a save from a newer version without asking. Never delete a
  damaged or unloadable save (move it aside). Never use pickle. Never store absolute
  paths, user/machine names, or local times.
* `src/persistence/` does all file I/O and imports no pygame.
* `settings.json` (music and sound-effect volumes, `src/audio_settings.py`; the RECORD
  PLAYTEST LOG switch, `src/playtest_settings.py`; whether the practice match's picture page was seen,
  `src/practice_settings.py`) sits beside `profile.json` and is not
  part of the run save (no schema version or migration). A missing or damaged file falls
  back to the defaults (bad volumes clamp to 0-100 in steps of 5; any switch value but
  `true` means off) and is never deleted, only rewritten (keeping its other keys) by the
  next change.
* Playtest log privacy: local-only and opt-in (off by default), one JSON Lines file per
  run in `<app-data>/playtest/` (`src/persistence/playtest_log.py`, events built by
  `src/playtest_recorder.py`), never part of the run save. It must never change gameplay,
  a random stream, or the save, and a write failure is ignored. It holds no typed team or
  player names, user or machine names, absolute paths, or local times (UTC timestamps and
  elapsed seconds only; catalog rival names are fine).
* `ProfileController` in `src/profile.py` serves the desktop's profile and menu data. The
  old auto-battler and its terminal client are gone (git history keeps them): never
  create, open, or delete their `cfb_battler.db`; leave any copy on a player's disk alone.

## System map

* Consult [SYSTEM_MAP.md](SYSTEM_MAP.md) before navigating or changing a feature. Update
  its entries in the same change when feature locations, responsibilities, entry points,
  or test locations materially change.
* Keep entries short and verified against the code, with no rule text. Routine changes
  need no edit.

## Development and Tests

* Python 3.10 or newer. Install the test dependencies (pytest, pytest-xdist) with
  `.venv/bin/python -m pip install -e ".[test]"`.
* Routine: while working, run the quick group or just the files you touched; at the end of
  every prompt and before any commit, run the full suite and report its pass count and
  time.
  * Quick group (about 15 s): `SDL_VIDEODRIVER=dummy .venv/bin/python -m pytest -m "not slow"`
  * Full suite: `SDL_VIDEODRIVER=dummy .venv/bin/python -m pytest`
* Tests run in parallel by default (`-n auto --dist loadgroup` in pyproject `addopts`,
  sized in `tests/conftest.py`): the whole suite or a folder uses one worker per core, one
  file or single tests (`file.py::test`) run in-process, a few files get one worker each.
  Debug on one core with `-n0`; `-p no:xdist` does not work with the default options.
* Mark every test that takes over about 0.3 s (setup + call + teardown, on one core) with
  `@pytest.mark.slow`. After adding or changing tests, list unmarked slow ones:
  `SDL_VIDEODRIVER=dummy .venv/bin/python -m pytest -n0 -m "not slow" --find-slow`
  (`--slow-threshold` changes the 0.3 s).
* Keep tests cheap: build state directly (or patch a seeded run's shop offer) instead of
  searching many seeded runs; try the seeds that hit first with `seeds_first`
  (`tests/football_run_driver.py`); keep seed sweeps to the smallest count whose bound has
  about 4 standard deviations of margin; share read-only expensive setup per worker
  (`tests/rival_cache.py`, the deep run in `test_run_save.py`) and keep such tests on one
  worker with `@pytest.mark.xdist_group`. Timing checks measure CPU time
  (`time.process_time`) so parallel load can't make them flaky.
  [docs/test-suite-report.md](docs/test-suite-report.md) records what was cut and why.
* `--shuffle=SEED` (or `--shuffle=reverse`) runs the tests in another order to catch order
  dependence.
* Tests use temporary folders (`tests/conftest.py` isolates the app-data and home folders
  per test) and never access the local game database or a shared fixed path.
