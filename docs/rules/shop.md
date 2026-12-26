# Shop, rarity unlocks, coaches, Sponsors, and Payday cards

Code: `football_shop.py`, `football_shop_models.py`, `football_shop_catalog.py`,
`football_shop_offers.py`, `football_rules.py` (coach-upgrade math),
`football_coach_effects.py` (the situational coaches of plan steps 22F, 22K, and 29). Screens:
`src/ui/football_shop_view.py`, `football_shop_roster.py`, `football_player_popup.py`,
`football_shop_unlock.py`, `coach_upgrade_art.py`. The approved picture:
[shop-22k.png](../mockups/balatro/shop-22k.png). Transfers: [perks.md](perks.md).

## Sections and slots (plan step 22K)

* Two sections. **TEAM**: player upgrades, coaches, Transfers, Sponsor, and Bye Week.
  **PLAYBOOK**: plays, defense calls, bonus and energy cards, the services, and the Payday
  cards.
* Each has 4 open slots. Slot 5 costs 4 AP, then slot 6 costs 5 AP (`SLOT_UNLOCK_COSTS`);
  slot 5 must be unlocked first. Unlocks last for the run.
* **The assistant coach slot** (plan step 29): TEAM's first slot always offers an assistant coach, in
  every shop, after every Next Day, and for rivals too (`_draw_coach`). Every coach unlocked by the week
  that isn't owned is equally likely. It is drawn first, on the shop's own stream, and no coach is on
  offer twice. With five coaches it still shows one (SELL A COACH FIRST). With none left it is an ordinary
  offer without the frame. The other slots can show coaches too, unframed. `coach_slot` on the slot state
  says whether to draw the frame ([screens.md](screens.md#shop-depth-chart-and-playbook)); it stays on
  after the coach is bought.

## A visit

* Each shop adds 12 new AP (`ACTION_POINT_BUDGET`), plus 1 per Sponsor, to
  whatever the last shop left: unspent AP carries over, any amount, with no limit and no
  interest (`FootballShop.open_next_visit`). That includes a Bye Week and the playoff
  rounds. AP left after the championship shop (week 13) does nothing.
* Next Day costs 1 AP the first time in a shop, then 2, then 3, with no limit; every new
  shop starts at 1 again. The price is the day number (`next_day_price`), derived and
  never saved: read `FootballShop.next_day_price` or `FootballShopState.next_day_price`,
  never a number of your own. It is refused when the AP on hand is short.
* Next Day rerolls every unlocked offer. It clears same-day purchase
  exclusions for player upgrades and plays/schemes; a coach you own stays out, and
  Remove One Card stays once per visit. It is blocked while a card removal is pending.
* PLAYBOOK slots are separate offers: the shop buys the clicked slot by index,
  and another slot showing the same card stays buyable. A bought card stays in its slot
  as PURCHASED until Next Day or the next visit, like player upgrades.
* Remove One Card is a Rare-labelled service, not a deck card. It is once per visit:
  after it is used, Next Day rerolls and slot unlocks do not offer it again until the
  next visit. A purchase opens the Playbook for exact-copy selection or cancellation.
* Card upgrades (plan step 22G): Power Upgrade (Rare) and No-Tire Upgrade (Very
  Rare, 4 AP) are services like Remove One Card. Buying one opens the Playbook in
  UPGRADE MODE to pick one owned play or defense call copy (never a bonus or energy
  card, never a copy that already has it) or cancel (Esc or CANCEL SELECTION); AP is
  spent only on the pick. Each is offered at most once per visit (not in two slots, and
  not again after it was bought that visit) and only while some copy can take it. The
  pending pick is saved like a pending removal (`pending_removal`, the field now holds
  either), and blocks the same things. Effects: [cards-and-hands.md](cards-and-hands.md).
* The Depth Chart and Playbook reviews are read-only except for those pending-pick
  flows. Keep them tied to the current run's roster, coach assignment, upgrades, and
  owned deck copies.
* Pending (next-match) player upgrades clear only when a match result is recorded, not
  on a Bye Week.

## Rarity unlocks by week

`RARITY_UNLOCK_WEEKS` in `football_shop_models.py`, counted by the shop's
`game_number`, so a Bye Week does not shift it.

| Shop before week | Adds | So these appear |
|---|---|---|
| 1-2 | Common | |
| 3 | Uncommon | Draws, Breather, later-downs, red-zone, new-play, same-lead, strong-early, 3rd-down, punishes-repeats, same-call, new-call, and goal-line special cards |
| 5 | Rare | Opponent Discard, Water Break, two-minute, comeback, grows, copies, draws, stays-up, stronger-when-they-convert, ball-hunter special cards, and Power Upgrade |
| 7 | Very Rare | the Draw & Discards, Challenge, Second Wind, tires-the-rival calls, No-Tire Upgrade |
| playoffs | everything | |

* It covers every shop item (player upgrades, plays & schemes with bonus and energy
  cards, coaches, Transfers, Sponsor, Payday cards, Bye Week) in first offers, Next Day rerolls, and new slot
  unlocks.
* The card upgrades follow the lock: Power Upgrade once Rare unlocks (week 5), No-Tire
  once Very Rare does (week 7). Remove One Card (labelled Rare) ignores it.
* Rivals' simulated shops use the same `FootballShop` and schedule.
* Offers already rolled in a saved visit stay as saved (a removed variant shows as its
  plain card). Nothing new is saved for the
  odds (`rival_builder` stays 1, and a match in progress keeps its rival); card upgrades
  themselves are saved on their copies (format 14, [saves.md](saves.md)).

## Odds (plan step 22H)

* A play or call is one item per play and version (Inside Run RED ZONE is one item); its lead
  is then picked evenly from the four on the shop's stream. So 16 leads-and-plays don't crowd
  out the rest.
* Every unlocked, eligible item is equally likely in every slot (TEAM's first slot aside), except the
  plays and calls: together they keep the share of PLAYBOOK they had before plan step 29 added versions,
  split evenly between all of them, plain ones included (`play_call_item_weight(week)`:
  `PLAY_CALL_WEIGHTS`, the total for each rarity, over `PLAY_CALL_ITEMS`, how many items share it; a
  test checks the counts). So a new version makes each play and call rarer, never the bonus cards,
  services, or Payday cards.
  `SHOP_ITEM_WEIGHTS` in `football_shop_models.py` is the other dial: one weight per item
  for each rarity, all 1. An item's chance is its weight over the total weight of all
  eligible items in the section, so Very Rare at 0.5 makes each Very Rare item half as
  likely. One seeded draw per slot (`_draw_card` in `football_shop_offers.py`).
* Remove One Card, Power Upgrade, and No-Tire Upgrade are ordinary items in the PLAYBOOK
  pool with their limits above. An item that can't be offered (locked, not
  eligible, already in the offer where repeats aren't allowed) is out of the total.
* Transfers count as one item per position and rarity; the perks are then picked evenly.
  At most one Transfer per position is visible at a time.
* Sponsor is one item, not eight: once drawn, the shop's stream picks evenly among the
  positions without one.
* TEAM never shows the same item twice at once. PLAYBOOK may repeat a play, call, or bonus
  card, never a service or a Payday card.
* Everything unlocked, TEAM's other slots are about 77% player upgrades, 15% coaches (a given one 0.4%),
  6% Transfers, and 0.4% each for Sponsor and Bye Week. PLAYBOOK is about 4% Payday cards. How often
  a season shows each: [shop-build-balance.md](../shop-build-balance.md#what-a-season-of-shops-shows).

The unlock popup (`football_shop_unlock.py`): when the human opens the shop before week
3, 5, or 7, "UNCOMMON CARDS UNLOCKED", "RARE CARDS UNLOCKED", or "VERY RARE CARDS
UNLOCKED" blocks the shop until closed. Title and border in `rarity_color`, one OK
button; Enter, Esc, or a click outside closes it.

* It is derived from the week (`rarity_unlocking_at`). The shop view remembers it was
  closed for the visit, so the Depth Chart / Playbook round trip does not show it again,
  while Continue or a restart into that visit does.
* Never in other or playoff shops. There is no other reminder of upcoming unlocks.

## Head coaches

The strategy a run is built around (plan steps 26 and 28). Two are hired when the run starts, one a side,
each picked on its own ([screens.md](screens.md#coach-pick-and-player-draft)), and stay all run. Each has
one rule and nothing else: no power bonus, no weakness. Code: `football_coaches.py` (the catalog:
one line a coach), `football_head_coaches.py` (the rules). Wording, in one place:
`src/ui/football_head_coaches.py`. Measured values: [head-coach-balance.md](../head-coach-balance.md).

* **The offer:** three different coaches a side, from all eight, by the run's seed on a stream of its own
  (`random_offer`). All 16 are there from the first run, there are no rerolls, and the offer is saved.
* **Rivals** get one random coach a side from all eight, on their `"coaches"` stream ([ai.md](ai.md)).

| Coach | Side | Sentence | Exact rule |
|---|---|---|---|
| Run Heavy | Offense | Every run gains more yards. | +2 yards on a run |
| Many Plays | Offense | A play you haven't run this drive gains more yards. | +2 yards on a play type not run yet this drive; the first play of a drive always counts |
| Pass Heavy | Offense | Every pass gains more yards. | +2 yards on a completed pass |
| Same Play | Offense | Running the same play again gains more yards. | +4 yards when the team's last play this drive was the same type |
| Star Player | Offense | Leading two plays in a row gains more yards. | +5 yards when the same position led the team's last play this drive |
| Big Hand | Offense | You start every offensive drive with more cards. | The offensive hand is 1 card bigger ([cards-and-hands.md](cards-and-hands.md#hands)) |
| Big Saver | Offense | Unspent AP makes every play gain more yards. | +½ yard for each 3 AP left when the shop closed, up to +2 (12 AP); rivals use their real leftover AP |
| 4th Down | Offense | 4th-down plays gain more, and kicks go farther. | +4 yards on a 4th-down play, +5 points on field goals in range, punts 5 yards longer ([kicks.md](kicks.md#4th-down-head-coach)) |
| Takeaways | Defense | Your defense takes the ball away more often. | +1 percentage point of turnover chance on every rival play, whatever the call |
| Same Call | Defense | Repeating your last defense call makes it stronger. | Rival plays gain 2 fewer yards while the call stops the same play as the team's call on its previous defensive drive this game |
| Run Wall | Defense | Rival runs gain less, whatever your call. | Rival runs gain 1 yard less |
| Pass Wall | Defense | Rival passes gain less, whatever your call. | Completed rival passes gain 2 fewer yards |
| Many Calls | Defense | Changing your defense call each drive makes it stronger. | Rival plays gain 1 yard less while the call stops a different play than the team's call on its previous defensive drive this game; the first drive doesn't count |
| Hand Raid | Defense | Rivals start every drive with fewer cards. | The rival's offensive hand is 1 card smaller, never below 1 |
| Wear Down | Defense | Every rival play tires its lead more. | The lead of a rival play loses 1 more bar ([energy.md](energy.md#bars)) |
| Last Line | Defense | Rival plays near your end zone gain less. | Rival plays that start inside your 30 gain 3 fewer yards |

* **Any lead.** They work whoever leads the card, unlike a player's perk. A "play" is one of the
  four play types; a call repeats when it stops the same type, whoever leads either.
* **They stack** with player perks and the shop's assistant coaches. Takeaways and Ball Hawk
  together add at most 6 points (`MAX_TAKEAWAY_BONUS`).
* **Yards follow the perks' rules** ([plays.md](plays.md#player-perks-on-plays)): only on a gain,
  before the family multiplier and the clamp; never on an incompletion, sack, loss, or turnover.
* **Tries:** no head coach works on a two-point try, and a try is no play of the drive.
* **Challenge:** a play a Challenge overturned was never run (`perk_history`).
* The last defensive drive carries over halftime and into overtime, not into the next game. A
  drive's own list of plays starts empty after halftime like any drive's.
* **Where a coach is named:** the hover box, Depth Chart, player popup, and Collection for yours; the
  shop's NEXT OPPONENT box and the scoreboard for the rival's. A rival's Same Call or Many Calls is only
  "SECRET" ([defense.md](defense.md#the-call-is-secret-from-the-offense)). No badge, Play Log line, or
  event records that a coach worked. A coach never turns a card's title gold.

## Paused

Small Playbook (`PAUSED_SHOP_COACHES`) is never offered: a run starts with 8 offensive cards, so
its bonus would always be on. Its code and value stay.

## Coaches

* A team owns at most 5 (`MAX_OWNED_COACHES`); the two head coaches picked at the start
  don't count. With 5, coach offers still appear but can't be bought: the engine refuses
  and the button says SELL A COACH FIRST.
* Offered from week 1, by the rarity weeks. Common and Uncommon cost 3 AP, Rare 4, Very
  Rare 6. 38 in all, 37 offered (`COACH_UPGRADE_CATALOG`):

  | Rarity | Coaches |
  |---|---|
  | Common | Two-Minute Drill, Front Seven Film, Fourth-Quarter Conditioning ("4th-Qtr Conditioning" on cards), Iron Lungs, Go-For-It Coach, Special Teams Coach, Ground Game, Air Show, Run Stuffers, Pass Blanket |
  | Uncommon | Halftime Adjustments, Tempo Install, Vertical Threat, Ball-Security Clinic, Balanced Attack, Keep the Chains, Small Playbook (paused), Open Field, Bombs Away, Run It Back, Star Treatment, Card Counter, Run Blitz, Pass Rush, Film Loop, Disguise, Takeaway Spark, Empty Hands |
  | Rare | Next Man Up, Deep Rotation, Multiple Looks, Identity Offense, Identity Defense, War Chest, Win Streak, Heavy Legs, Bend Don't Break |
  | Very Rare | Coach of the Year |

* Each can be owned once at a time. **Selling** (`FootballShop.sell_coach`) pays half the
  current price, rounded down (`coach_sale_price`: 1, 2, 3 AP), any time in an open visit
  except while a card pick is pending. A sold coach may be offered again from the next
  reroll, slot unlock, or visit; if it was bought that same day its slot is left empty.
  SELL takes two presses ([screens.md](screens.md#shop-depth-chart-and-playbook)).
* Each team's coaches affect only that team's match snapshot (`team_a_coach_upgrades` /
  `team_b_coach_upgrades`; rivals buy theirs in their simulated shopping).
* Plan step 22K removed Booster Club Drive, Facilities Fund, Rhythm Install, Disguise
  Package, Clean-Pocket Protection, Punt Return Lane, Kickoff Return Lane, and Field-Goal
  Lab; step 22F removed Huddle Up and Option Fit Clinic. Old saves:
  [saves.md](saves.md).

## Strategy coaches (plan step 29)

Each rewards one way to build a team. Strength of each: [shop-build-balance.md](../shop-build-balance.md).
Amounts are the catalog's (`_strategy_coaches`), caps in `football_rules.py`, sentences in
`football_coach_upgrade_details.py` (`COACH_SENTENCES`, used everywhere word for word).

| Coach | Exact rule |
|---|---|
| Ground Game | A run gains ½ yard more for each run in a row just before it this drive, up to +1½. Any run play |
| Air Show | A pass gains 2½ yards more when the team's last play this drive was a completed pass (a sack isn't one) |
| Open Field / Bombs Away | The lead of each of your runs / passes has 15% more Big Play |
| Run It Back | A play of the same type as your last play this drive costs its lead no energy ([energy.md](energy.md#bars)) |
| Star Treatment | An offensive player who leads 5 or more owned plays has +5 power (tries too, like any power). Versions count; bonus and energy cards don't |
| Card Counter | Plays gain ½ yard more for each card above 3 in your offense hand when you choose the play, up to +1½. The play itself and bonus cards count |
| Run Stuffers | Rival runs lose yards 5 percentage points more often |
| Pass Blanket | Rival passes fall incomplete 6 percentage points more often |
| Run Blitz / Pass Rush | Whoever leads your call has 8% more Big Play on rival runs / passes |
| Film Loop | Rival plays gain ½ yard less for each of your last defensive drives in a row this game whose call stopped the same play as this one, up to 1½ |
| Disguise | Rival plays gain 0.4 yards less for each different play your calls stopped earlier this game, before this drive, up to 1½ |
| Takeaway Spark | Plays gain 5 yards more on a drive your interception or fumble recovery started (not one after a kickoff, downs, or a blocked kick) |
| Empty Hands | Rival plays gain ½ yard less for each offense card the rival holds below 3 |
| Heavy Legs | Rival plays gain 5 yards less when their lead is tired before the snap (1½ bars or fewer, as shown) |
| Bend Don't Break | Rival plays gain ½ yard less for each first down they made this drive, up to 1½ |

* Yards follow the perks' rules: only on a gain, before the family multiplier and the -5 to 25 cap.
* The Big Play coaches work exactly like a higher stat: on top of upgrades and Home Run, up to 40%, the
  chance limits unchanged.
* Two-point tries get none of it but Star Treatment's power. A play a Challenge overturned never
  happened. Everything is counted from the match's events; nothing is saved.
* A drive's call is the one it ended with, so Hard's mid-drive change replaces it. Calls are remembered
  over halftime and into overtime. A takeaway as a half ends starts nothing: the next half begins with
  a kickoff.
* **Film Loop and Disguise are secret** when a rival has them ([defense.md](defense.md#the-call-is-secret-from-the-offense)).

## Sponsor

* Rare, 4 AP. The offer names one player without a Sponsor, picked on the shop's stream and
  saved with the offer. That player brings +1 AP to every later shop (not this one). One per
  player and no other limit, so up to +8.
* Signing a Transfer at the position loses it, and the confirmation says so.
* Not offered in the championship shop (week 13) or once all 8 players have one.

## Payday cards

* Run, Pass, Run Stop, and Pass Stop Payday: Uncommon, 2 AP. Buying one pays 1 AP at once
  per 2 matching owned cards, rounded down (`payday_payout`): run plays, pass plays, calls
  that stop a run, or calls that stop a pass. Every owned copy counts, special
  versions too; bonus and energy cards don't.
* The full 2 AP must be on hand. The card shows its live payout and may be bought even when
  it pays less than it costs. Each shows up at most once a visit, bought or not. They never
  join the deck.

## Bye Week

* A one-time TEAM card, not a coach: Very Rare (from the shop before week 7), 6 AP, once per
  run. It can't be sold, takes no coach spot, and doesn't count for Coach of the Year.
* Buying it locks it in (no refund or undo) and the shop stays open: the rest of the AP,
  Next Day included, can still be spent. The main button then skips that regular-season
  week's game without a result or record change (unspent AP carries over, as always; pending
  next-match player upgrades stay) and shows the BYE WEEK screen, whose OPEN NEXT WEEK
  SHOP opens the next week's shop. Never offered in a playoff shop. Skipping week 10 ends
  the regular season and seeds the bracket without creating a match.
* Saved as the shop's `bye_week` (none, "pending", or "used"). The shop's header box, tracker
  dot, and main button show a pending one ([screens.md](screens.md#shop-depth-chart-and-playbook)).

Effect math:

* Power bonuses apply after player, coach, energy, and scheme calculations. Matching bonuses add and cap at +20%.
* **Big Play upgrades** (plan step 29) add to the player's Big Play, up to 40% (`MAX_BIG_PLAY`). By rarity,
  for the whole run: +2 / 3 / 5 / 6% on offense and +1 / 2 / 3 / 4% on defense, since a point is worth less on
  offense ([big-play-balance.md](../big-play-balance.md)). For the next game: twice that. Prices, odds,
  rarities, and weeks are the other upgrades'.
* Effective stamina bonuses (Fourth-Quarter Conditioning / Iron Lungs: "your offensive /
  defensive players lose less power when tired") add to +0.30 and cap each player's
  effective stamina at 1.0. They only lower the power each lost bar costs; every player
  loses bars at the same rate.
* Family-yardage changes add and clamp to a 0.50-1.50 multiplier. Apply the net offense
  bonus minus the matching defense reduction in the beneficial direction: positive gains
  use `1 + delta`, negative gains `1 - delta`, zero is unchanged. Apply it after additive
  perks and before the −5 to 25 yard result cap. Incomplete passes and interceptions stay
  zero; play risks, losses, and breakaways are unchanged (a breakaway's gain range is
  fixed).
* Relative clock changes add and clamp to 0.75-1.25, rounding half-up to whole seconds
  with a one-second minimum. Incomplete passes stay 5 seconds; conversions and special
  teams keep their clock rules.
* Depth Chart power projections exclude energy and scheme.

Special Teams Coach (`FootballCoachUpgradeKind.SPECIAL_TEAMS`): [kicks.md](kicks.md#special-teams-coach).

The situational coaches (`football_coach_effects.py`; first guesses, step 23 tunes):

* **Halftime Adjustments** (Uncommon): if the team trails when the 1st
  half ends (the score in the first event of period 2), all 8 players get +5 flat power
  (like a perk's, before energy) for the whole 2nd half and every overtime. Set then;
  it stays on after taking the lead. A tie is not trailing.
* **Go-For-It Coach** (Common): a 4th-down offensive play (not a punt, field
  goal, or try) gets +2 yards, and its lead loses no bars that snap
  ([energy.md](energy.md)).
* **Next Man Up / Deep Rotation** (Rare): the offensive / defensive players never
  keep less than 75% of their power from tiredness ([energy.md](energy.md)).
* **Multiple Looks** (Rare): +1 yard per different play the offense has run
  this drive, up to +4 (there are four) ([plays.md](plays.md)).
* **Identity Offense** (Rare): 6+ owned run plays give run plays +2 yards; 6+ owned pass
  plays give pass plays +2. A new run starts with 4 of each. Every owned copy counts, wherever it
  is; bonus and energy cards don't. Both can be on.
* **Identity Defense** (Rare): 6+ owned defense calls that stop a run give
  rival run plays -2 yards; 6+ that stop a pass give rival pass plays -2. It
  works whatever the current call is, so it reveals nothing about it. Both can be on.
* **Balanced Attack** (Uncommon): a run right after a pass, or a pass right after a run, on
  the same drive gains +2 yards. A drive's first play gets nothing.
* **Keep the Chains** (Uncommon): each first down earned on this drive gives later plays +1
  yard, up to +3.
* **Small Playbook** (Uncommon, paused): with 8 or fewer cards in the offensive playbook, plays gain
  +2 yards. Every owned copy counts, bonus and energy cards too.
* **War Chest** (Rare): +1 power for all 8 players per 5 AP left when the match starts, up
  to +5. The AP isn't spent.
* **Win Streak** (Rare): +1 power for all 8 per win in a row before the match, up to +5
  (`win_streak` in `football_run_state.py`). A loss resets it, a Bye Week neither adds nor
  breaks it, playoff wins count.
* **Coach of the Year** (Very Rare): +2 power for all 8 per other coach owned, up to +8.
* Those last three are flat power like Halftime Adjustments' (added before energy). The match
  fixes the total at its start and saves it (`team_a_coach_power` / `team_b_coach_power`).
* All of them read public facts only (score, down, the drive's snaps, owned decks and
  coaches), so they are in the blind estimate (YDS LIVE, every AI offensive choice) and
  resolution alike: estimate = resolution.
* A hover box shows the current value of War Chest, Win Streak, Coach of the Year, Small
  Playbook, the Identity coaches, and Star Treatment (`coach_upgrade_status`).
* Rivals' values: [ai.md](ai.md#shopping-footballaishoppolicy).

## Landing screen

UI only; layout, order, and look in [screens.md](screens.md#shop-depth-chart-and-playbook).
YOUR PLAYERS (`football_shop_roster.py`) has eight position tiles, offense left, defense right.

* Each tile shows the player's head cropped from their
  [picture](screens.md#player-pictures) (`player_art.player_head`,
  a helmet when it is a signed Transfer), the position code, the
  coached power the Depth Chart's MODIFIED view shows (`shop.coached_player_stats` on the
  run roster, fresh) to one decimal (`format_power`; the Depth Chart uses it too), and
  the gold NEXT GAME hourglass while one is pending.
* A purchase that raises a tile's power flashes it green with a "+N" chip for
  `POWER_FLASH_MS` (800 ms). A temporary power upgrade (next match only) leaves the
  number and flashes gold "+N NEXT". A coach power upgrade flashes its four tiles.
  Nothing else flashes (`PowerFlashTracker`).
* A player with a Sponsor has a gold "+1" badge on the tile, the player popup, and the Depth
  Chart.
* A player upgrade lasts for the NEXT GAME (a gold hourglass) or the WHOLE RUN (a blue circle with a
  white up arrow): the same symbol, color, and words (`upgrade_symbols.py`) on the shop card, its
  hover box, the Depth Chart, the player popup, and the Collection. In a match, the Depth Chart says THIS
  GAME.
* Player-upgrade cards show the portrait, position, the change, its stat, and that symbol and words. Coach cards show the coach's picture, name, and short line (plan step 29's show their whole
  sentence, with a smaller picture when it takes three lines). Play and
  defense-call cards show their art, the positions, the standard yards and clock or a
  defense's two boxes, and their variants ([match-screen.md](match-screen.md)).
* Only an offer's price button buys (raised or not). Messages after a decision show in
  the bottom bar's note spot.

Player popup (`football_player_popup.py`, 860 × 520), opened by a click or Enter/Space on
a tile:

* Left: position title and "N OF 8 · OFFENSE", the sprite (TRANSFER ribbon and tier line
  when signed), the name, and DRAFTED -> NOW power / Big Play / stamina in the Depth
  Chart's colors.
* Right, scrolling when tall (wheel, Page Up/Down, Home/End): each perk (its name and sentence, and
  Bounty Hunter's AP so far during a game); the upgrades (the Depth Chart card back's rows, and the Sponsor); COACHES (the
  side's head coach and its sentence, plus owned assistant coaches that change that
  side's player stats, the whole-team ones included).
* Prev/next arrows and Left/Right step through all eight and wrap. Esc, the close button,
  or a click outside close it and return focus to that player's tile.
* It blocks the shop like the Transfer confirm (`popup_open`).
