# The run (Godot)

Everything around the match in `godot/`: draft, shop, rivals, season, playoffs, saving. The match itself: [match.md](match.md).
Code: `godot/rules/season.gd` (the run), `shop.gd`, `shop_items.gd` (every price, rarity, and chance), `rivals.gd`, and `godot/saving/saved_run.gd`.
There are no screens yet. `godot/make/season.sh NUMBER easy|standard|hard` prints a whole run.

A screen asks `phase` what is needed, reads the `..._view()` functions, and makes every decision through `SavedRun.decide(name, with)`. A decision that
can't be made says why in plain words and changes nothing.

## Starting

* Team name, color, and difficulty. Then three random head coaches a side: pick one of each. No rerolls.
* **Draft:** one pick for each of the eight positions, offense first. Each has three players with different perks. No perk is on your team twice.
* Each drafted player has one strength and one weakness, in different stats, and the three choices each have a different strength. An offense player's stats
  are power (60, 50, 40), stamina (GOOD, NORMAL, BAD), and big play (+3%, 0, -3%). A defender's third stat is takeaways (+2%, 0, -2%).
* **Deck:** 8 plain cards, 2 of each play. There is no defense deck.

## Shop

Before every match. 12 AP each time, and what you don't spend carries over.

* **TEAM and PLAYBOOK**, 4 slots each. Slot 5 costs 4 AP and slot 6 costs 5, in each section, and they stay open all run.
* **NEXT DAY** changes every offer: 1 AP, then 2, then 3, starting again at 1 in the next shop.
* **What is offered:** TEAM's first slot is always an assistant coach. Every other slot first picks a kind by the parts below, then any item of that kind,
  all equally likely. A kind with nothing to offer yet is left out. Nothing is offered twice at once, and never something that would do nothing.

  | TEAM | Parts | AP | PLAYBOOK | Parts | AP |
  |---|---|---|---|---|---|
  | Player upgrade | 6 | 3 | Special card | 4 | 2, Very Rare 4 |
  | Assistant coach | 3 | 3, Rare 4, Very Rare 6 | Scheme upgrade | 3 | 3 |
  | Transfer | 2 | 4 | Plain card | 2 | 2 |
  | Bye Week | 1 | 6 | Remove One Card | 1 | 2 |
  | | | | Card upgrade | 1 | 4 |
  | | | | Challenge | 1 | 4 |

* **Rarities unlock** in the shops of weeks 3 (Uncommon), 5 (Rare), and 7 (Very Rare).
* **Assistant coaches:** five at most, no two alike. They sell for half, rounded down.
* **Player upgrades** last all run, with no limit on one player. Stamina isn't offered to a player it can't help: that counts his stamina, his perk, and your coaches.
  Iron Lungs isn't offered with Same Defense.
* **Transfer:** two strengths, no weakness, and any perk of that side. He replaces that position's player, whose upgrades are lost; upgrades of the scheme stay. Once a
  position a run. The offer says who goes and what is lost.
* **Remove One Card** and the **card upgrade** (Window +1 yard) are each sold once a shop. A deck never goes below 4 cards, and a card is upgraded once. You pay only when
  you pick the card, so changing your mind is free.
* **Challenge** is bought once and works in every match after. **Bye Week** skips this week's match, once a run, and is never sold in the playoffs.

## Rivals

* A run draws 20 different teams from the 100, never your name or color: one for each week and 10 reserves. Week 7's rival is the same however you play.
* `LEVELS` in `rivals.gd` is all that week and difficulty change: power on offense, power on defense, special cards, and scheme yards. It grows every week and again in
  the playoffs. **Its numbers are first guesses; step 3 balances them.**
* A rival has 8 cards, its two true labels, and no coaches, perks, or shopping. It plays by your rules.
* The shop shows its name, color, labels, and four offense players' power. **Its defenders' power and scheme upgrades are never handed to a screen, printed, or logged**;
  only the save file holds them.

## Season and playoffs

* Ten weeks (`WEEKS`, the only place that says it). Three losses and you are FIRED. A Bye Week is no win and no loss.
* **Playoffs:** eight teams. Your seed is your losses plus one. The other seven are drawn from teams you met and the reserves. 1 plays 8, 4 plays 5, 3 plays 6,
  and 2 plays 7. The better seed wins 60% of the games that aren't yours.
* A shop comes before each round. Lose and you are ELIMINATED; win all three and you are CHAMPION.

## Saving

* **One run**, in Godot's own app-data folder: `run.json`, and `run.backup.json`, the good save before it. Never the Python game's folder. The environment variable
  `DRAFT_DRIVE_SAVE_FOLDER` saves somewhere else; every test sets it to a temporary folder.
* Saved after every decision that worked, the match's too. Deleted when the run ends or is quit.
* The file is `{version, checksum, run}`. It is written as `run.new.json`, read back, and then swapped in.
* **A damaged save** is moved aside as `run.damaged-1.json`, never deleted, and the backup is loaded. **A save from a newer version** is never loaded, changed, or deleted.
* A loaded run goes on exactly as it would have. Every kind of chance has its own dice, whose state is saved as text; JSON's decimals are turned back into whole numbers.
* Only ids are saved, never a line of text, a path, or a time. An id the game doesn't know makes the save damaged.
* **Changing what is saved** adds 1 to `VERSION` and a step that brings the older version up to it, with a test.
