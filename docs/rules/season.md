# The run (Godot)

Everything around the match in `godot/`: draft, shop, rivals, season, playoffs, saving. The match itself: [match.md](match.md).
Code: `godot/rules/season.gd` (the run), `shop.gd`, `shop_items.gd` (every price, rarity, and chance), `rivals.gd`, and `godot/saving/saved_run.gd`.
The screens: `godot/game.gd` and `godot/screens/` ([VIEWS.md](../../godot/VIEWS.md)). `godot/make/season.sh NUMBER easy|standard|hard` prints a whole run.

A screen asks `phase` what is needed, reads the `..._view()` functions, and makes every decision through `SavedRun.decide(name, with)`. A decision that
can't be made says why in plain words and changes nothing.

## Starting

* Team name, color, and difficulty. Then three random head coaches a side: pick one of each. No rerolls.
* **Draft:** one pick for each of the eight positions, offense first. Each has three players with different perks. No perk is on your team twice.
* Each drafted player has one strength and one weakness, in different stats, and the three choices each have a different strength. An offense player's stats
  are power (60, 50, 40), stamina (60, 50, 40), and big play (+3%, 0, -3%). A defender's third stat is takeaways (+2%, 0, -2%).
* **Deck:** 8 basic cards, 2 of each play. There is no defense deck.

## Shop

Before every match. 12 AP each time, and what you don't spend carries over.

* **TEAM and PLAYBOOK**, 4 slots each. Slot 5 costs 4 AP and slot 6 costs 5, in each section, and they stay open all run. Slot 6 comes after slot 5.
* **NEXT DAY** changes every offer: 1 AP, then 2, then 3, starting again at 1 in the next shop.
* **One price for each kind of item**, whatever its rarity, the same all run. Tune a price only for the whole kind.
* **What is offered:** TEAM's first slot is always an assistant coach (unless you own every one unlocked so far). Every other slot first picks a kind by the parts below, then a
  rarity, then any item of that kind and rarity. A kind with nothing to offer yet is left out. Nothing is offered twice at once, and never something that would do nothing.

  | TEAM | Parts | AP | PLAYBOOK | Parts | AP |
  |---|---|---|---|---|---|
  | Player upgrade | 6 | 2 | New card | 6 | 2 |
  | Assistant coach | 3 | 4 | Scheme upgrade | 3 | 2 |
  | Transfer | 2 | 5 | Remove One Card | 1 | 2 |
  | Bye Week | 1 | 6 | Card upgrade | 1 | 4 |

* **Rarity means two things: when something unlocks, and how strong it is. Never dearer, and never offered less often.** They unlock in the shops of weeks 3 (Uncommon), 5 (Rare),
  and 7 (Very Rare). Every unlocked rarity that has something to offer is equally likely, the same for upgrades, plays, and coaches:

  | Week | Common | Uncommon | Rare | Very Rare |
  |---|---|---|---|---|
  | 1 and 2 | all | | | |
  | 3 and 4 | half | half | | |
  | 5 and 6 | a third | a third | a third | |
  | 7 and later | a quarter | a quarter | a quarter | a quarter |

* **New cards** always join the deck and never replace a card, with no limit on copies. Common is a basic play, called that in the shop (BASIC SHORT PASS); one with a bonus is called NEW SHORT PASS. Uncommon: REPEAT (the card's name), RED ZONE, LAST 2:00. Rare: SWITCH, COPIES, FRESH LEGS,
  CHALLENGE. Very Rare: GROWS, WEAR DOWN. Each name of one rarity is equally likely. CHALLENGE ([what it does](match.md#the-match)) is no play, so it is never called one.
* **Assistant coaches:** five at most, no two alike. They sell for half, rounded down.
* **Player upgrades** last all run, with no limit on one player: power, stamina, and big play for offense, power, stamina, and turnover for defenders. Their sizes: [match.md](match.md#items-one-table).
* **Stamina** isn't offered in a size that would save him nothing more than a smaller one, which happens only near 100; that counts his perk, his upgrades, and your coaches.
* **Transfer:** two strengths, no weakness, 8 more power and 10 more stamina than a drafted player (`TRANSFER_POWER`, `TRANSFER_STAMINA`: up to 68 and 70), and any perk of that side. He replaces that position's player, whose upgrades are lost; upgrades of the scheme stay. Once a
  position a run. The offer says who goes and what is lost.
* **Remove One Card** and the **card upgrade** (Window +1 yard) are each sold once a shop. A deck never goes below 4 cards of any kind, and its last play can't be removed. A play is upgraded once; a special card can't be. You pay only when
  you pick the card, so changing your mind is free.
* **Bye Week** skips this week's match, once a run, and is never sold in the playoffs.

## Rivals

* A run draws 20 different teams from the 100, never your name or color: one for each week and 10 reserves. Week 7's rival is the same however you play.
* `LEVELS` in `rivals.gd` is all that week and difficulty change: power more for each offense player, on average, the same for its
  defenders, special cards, and scheme yards. It grows every week and again in the playoffs. It was fitted to the [plan's targets](../simpler-game-plan.md#13-balance-targets) with the good simulated player below. To make a difficulty easier or
  harder, change its rows and run `make/seasons.sh`.
* **Its players' power is uneven, in steps of 2** (`RIVAL_SPREAD`): each of the four is 0, 2, or 4 above or below the rest, and what `LEVELS` adds is dealt 2 at a time. So your small
  power upgrades count against some of them.
* A rival has 8 cards, its two true labels, and no coaches, perks, or shopping. It plays by your rules.
* The shop shows its name, color, labels, and four offense players' power. **Its defenders' power and scheme upgrades are never handed to a screen, printed, or logged**;
  only the save file holds them.

## Simulated players

Both use only what a person can see (`godot/tests/`). `good_player.gd` looks one play and one defensive drive ahead, rests tired players, expects a rival drive of about 5 plays, plays to its coaches, and buys to a plan. `new_player.gd` is careful
in a match but has no plan. `make/season.sh` and `make/seasons.sh` take "good", "new", or "good RUN" (also PASS, BALANCED, DEFENSE, and ONE DEEP PASS and the like),
or "good POWER" (also BIG PLAY, TURNOVER, and STAMINA), who wants that kind of upgrade far more than the others, or "good LB" or "good RB QB" (any positions), who puts every upgrade into them, or "good MIX LB", who does that with the defenders' only. **After changing an upgrade, compare those with plain "good", which buys a
mix:** if one runs away, that kind piles up too well. `make/measure.sh piles` shows the same in single matches, `shares` what twelve upgrades
add when one, two, or all four players get them, and `stats` what each stat is worth.

## Season and playoffs

* Ten weeks (`WEEKS`, the only place that says it). Three losses and you are FIRED. A Bye Week is no win and no loss.
* **Playoffs:** eight teams. Your seed is your losses plus one. The other seven are drawn from teams you met and the reserves. 1 plays 8, 4 plays 5, 3 plays 6,
  and 2 plays 7. The better seed wins 60% of the games that aren't yours.
* A shop comes before each round. Lose and you are ELIMINATED; win all three and you are CHAMPION.

## What the screens are told

* `news` is what has to be shown before the next shop: the finished match, "BYE", or "BRACKET" (before each playoff round's shop). The decision `seen` puts it away.
* `last` is the latest decision's events, kept so a closed game goes on at the very panel it was on. `seen` with `[true]` says one panel of several was read.
* A player's numbers are always read from the card he would play (`Match.usual`), with everything that always works for him, the coaches included. No screen works them out.
* The match's team stats: [match.md](match.md#team-stats).

## Saving

* **One run**, in Godot's own app-data folder: `run.json`, and `run.backup.json`, the good save before it. Never the Python game's folder. The environment variable
  `DRAFT_DRIVE_SAVE_FOLDER` saves somewhere else; every test sets it to a temporary folder.
* Saved after every decision that worked, the match's too. Deleted when the run ends or is quit.
* The file is `{version, checksum, run}`. It is written as `run.new.json`, read back, and then swapped in.
* **A damaged save** is moved aside as `run.damaged-1.json`, never deleted, and the backup is loaded. **A save from a newer version** is never loaded, changed, or deleted.
* A loaded run goes on exactly as it would have. Every kind of chance has its own dice, whose state is saved as text; JSON's decimals are turned back into whole numbers.
* Only ids are saved, never a line of text, a path, or a time. An id the game doesn't know makes the save damaged.
* Version 2 (step 3) renamed plain and special cards to new plays and dropped defenders' stamina upgrades; a version 1 save still loads.
* Version 4 (step 4B) added the match's team stats, `news`, and `last`. A match already going when an older save loads starts its counts at zero.
* Version 5 (step 4D-1) made stamina a percent and a rating for both sides: GOOD, NORMAL, and BAD became 60, 50, and 40, and 10 more for a Transfer. In a match already going, each offense
  player keeps the bars he had and every defender starts rested.
* Version 6 (step 4D-1B) counts stamina in a match in parts of 960 instead of percent, and a scheme no longer holds its leader's numbers. Everyone keeps his share. In a match already going, a leader
  pays for each play from then on, and nothing for the ones he has faced. Real saves of versions 4 and 5, some in the middle of a drive, are in `tests/old_saves/`.
* Version 7 (step 4D-2) made Challenge a card. An older run that owns it gets one in its deck; in the middle of a match, a used one is in the discard pile and an unused one in the deck. An offer of it
  becomes a new card. Real version 6 saves, one able to challenge and one that already had, are in `tests/old_saves/`.
* **The team and settings** (`profile.gd`: name, color, playtest log and full screen on or off) are in `team.json` beside the run, written the same safe way (`safe_file.gd`). A damaged one is
  moved aside. A run keeps the name and color it started with.
  Version 2 (step 4C) added full screen, off at first; a version 1 file loads with the team kept.
* **NEW RUN on an ending** starts at once on the same difficulty. MENU goes to the main menu.
* **Changing what is saved** adds 1 to `VERSION` and a step that brings the older version up to it, with a test.

## The playtest log

* `playtest/run-NUMBER.jsonl` beside the run, one line a decision (`playtest_log.gd`). On from the start; PLAYTEST LOG in settings turns it off.
* It holds: difficulty, run number, window size; coaches and players offered and picked; every shop's offers, what was bought or sold, and the AP left; the hand, choice, and result of
  every play and drive; scores and stats; the ending; seconds spent in each shop and match, without pauses.
* It never holds a typed name, a user or computer name, a folder, or a local time, nor the rival's scheme or its defenders' power. The hand is written without its windows and chances.
  Only the fields listed in `PLAY` are copied from a play.
* It changes nothing: not the game, its dice, or the save. A problem writing it is ignored.
