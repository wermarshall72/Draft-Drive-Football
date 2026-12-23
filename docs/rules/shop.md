# Shop, rarity unlocks, and coach upgrades

Code: `football_shop.py`, `football_shop_models.py`, `football_shop_catalog.py`,
`football_shop_offers.py`, `football_rules.py` (coach-upgrade math),
`football_coach_effects.py` (plan step 22F's situational upgrades). Screens:
`src/ui/football_shop_view.py`, `football_shop_roster.py`, `football_player_popup.py`,
`football_shop_unlock.py`. Layout spec (layout A):
[shop-layout-proposal.md](../shop-layout-proposal.md). Transfers:
[perks.md](perks.md).

## A visit

* Each shop adds 12 new AP (`ACTION_POINT_BUDGET`), plus the +AP coach upgrades, to
  whatever the last shop left: unspent AP carries over, any amount, with no limit and no
  interest (`FootballShop.open_next_visit`). That includes a Bye Week and the playoff
  rounds. AP left after the championship shop (week 13) does nothing.
* Next Day costs 1 AP the first time in a shop, then 2, then 3, with no limit; every new
  shop starts at 1 again. The price is the day number (`next_day_price`), derived and
  never saved: read `FootballShop.next_day_price` or `FootballShopState.next_day_price`,
  never a number of your own. It is refused when the AP on hand is short.
* Next Day rerolls every unlocked offer. It clears same-day purchase
  exclusions for player upgrades and plays/schemes; coach upgrades stay run-unique and
  Remove One Card stays once per visit. It is blocked while a card removal is pending.
* Plays & Schemes slots are separate offers: the shop buys the clicked slot by index,
  and another slot showing the same card stays buyable. A bought card stays in its slot
  as PURCHASED until Next Day or the next visit, like player upgrades.
* Remove One Card is a Rare-labelled service, not a deck card. It is once per visit:
  after it is used, Next Day rerolls and slot unlocks do not offer it again until the
  next visit. A purchase opens the Playbook for exact-copy selection or cancellation.
* Card upgrades (plan step 22G): Power Upgrade (Rare, 3 AP) and No-Tire Upgrade (Very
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
| 3 | Uncommon | Draws, Breather, later-downs, red-zone, strong-early, 3rd-down, and punishes-repeats special cards |
| 5 | Rare | Opponent Discard, Water Break, two-minute, comeback, grows, stays-up, stronger-when-they-convert special cards, and Power Upgrade |
| 7 | Very Rare | the Draw & Discards, Challenge, Second Wind, tires-the-rival calls, No-Tire Upgrade |
| playoffs | everything | |

* It covers every shop item (player upgrades, plays & schemes with bonus and energy
  cards, coach upgrades, Transfers) in first offers, Next Day rerolls, and new slot
  unlocks.
* The card upgrades follow the lock: Power Upgrade once Rare unlocks (week 5), No-Tire
  once Very Rare does (week 7). Remove One Card (labelled Rare) ignores it.
* Rivals' simulated shops use the same `FootballShop` and schedule.
* Offers already rolled in a saved visit stay as saved (a removed variant shows as its
  plain card). Nothing new is saved for the
  odds (`rival_builder` stays 1, and a match in progress keeps its rival); card upgrades
  themselves are saved on their copies (format 14, [saves.md](saves.md)).

## Odds (plan step 22H)

* In every section, every unlocked, eligible item is equally likely in every slot.
  `SHOP_ITEM_WEIGHTS` in `football_shop_models.py` is the only dial: one weight per item
  for each rarity, all 1. An item's chance is its weight over the total weight of all
  eligible items in the section, so Very Rare at 0.5 makes each Very Rare item half as
  likely. One seeded draw per slot (`_draw_card` in `football_shop_offers.py`).
* Remove One Card, Power Upgrade, and No-Tire Upgrade are ordinary items in the Plays &
  Schemes pool with their limits above. An item that can't be offered (locked, not
  eligible, already in the offer where repeats aren't allowed) is out of the total.
* Transfers count as one item per position and rarity; the type is then picked evenly.
  At most one Transfer per position is visible at a time.
* Plays & Schemes slots may repeat a play, call, or bonus card, never a service.
* Everything unlocked, Plays & Schemes is about 13% plain cards, 73% special cards, 10%
  bonus and energy cards, and 3% services.

The unlock popup (`football_shop_unlock.py`): when the human opens the shop before week
3, 5, or 7, "UNCOMMON CARDS UNLOCKED", "RARE CARDS UNLOCKED", or "VERY RARE CARDS
UNLOCKED" blocks the shop until closed. Title and border in `rarity_color`, one OK
button; Enter, Esc, or a click outside closes it.

* It is derived from the week (`rarity_unlocking_at`). The shop view remembers it was
  closed for the visit, so the Depth Chart / Playbook round trip does not show it again,
  while Continue or a restart into that visit does.
* Never in other or playoff shops. There is no other reminder of upcoming unlocks.

## Coach upgrades

* Available from the shop before week 4 (after week 3), only the 9 Uncommon ones until
  week 5, when the 13 Rare ones join; Bye Week (Very Rare) from week 7. 23 in all. The
  two coach slots cost 4 AP and 6 AP to unlock.

  | Rarity | Coach upgrades (AP) |
  |---|---|
  | Uncommon | Two-Minute Drill, Front Seven Film, Fourth-Quarter Conditioning, Iron Lungs, Clean-Pocket Protection (3); Punt Return Lane, Kickoff Return Lane (2); Halftime Adjustments, Go-For-It Coach (3) |
  | Rare | Rhythm Install, Disguise Package, Tempo Install, Vertical Threat, Ball-Security Clinic (3); Booster Club Drive (4); Facilities Fund (5); Field-Goal Lab (4); Next Man Up, Deep Rotation, Multiple Looks, Identity Offense, Identity Defense (3) |
  | Very Rare | Bye Week (6) |

* Plan step 22F removed Huddle Up (+10% clock, Rare) and Option Fit Clinic (-10% Option
  yards under an Option call, Rare) and their effect kinds (save format 13 drops them
  from old saves; an offer slot holding one is empty for that visit). It added seven.
* Named coach upgrades are unique for the run, distinct from draft coaches and
  player-upgrade history. Each team's affect only that team's match snapshot
  (`team_a_coach_upgrades` / `team_b_coach_upgrades`; rivals buy theirs in their
  simulated shopping). Ordinary coach effects last for the run.
* The two +1 future-shop AP upgrades stack to +2 AP and apply only to later shops in the
  same run. They are not offered in the championship shop (week 13), since no later shop
  remains.
* Bye Week is Very Rare (so from the shop before week 7) and costs 6 AP, once per run.
  Buying it locks it in (no refund or undo) and the shop stays open: the rest of the AP,
  Next Day included, can still be spent. Finish Shop then skips that regular-season week's
  game without a result or record change (unspent AP carries over, as always; pending
  next-match player upgrades stay) and shows the BYE WEEK screen, whose OPEN NEXT WEEK
  SHOP opens the next week's shop. Never offered in a playoff shop. Skipping week 10 ends
  the regular season and seeds the bracket without creating a match.
* "Bye pending" is not saved: it is derived (Bye Week owned and no week skipped yet), so
  a run saved mid-shop restores with it pending and older saves load unchanged. The
  shop's header box, tracker dot, hint, and main button show it
  ([screens.md](screens.md#shop-depth-chart-and-playbook)).

Effect math:

* Power bonuses apply after player, coach, energy, and scheme calculations. Matching bonuses add and cap at +20%.
* Volatility reductions add to a 30% cap.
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

Plan step 22F's upgrades (`football_coach_effects.py`; first guesses, step 23 tunes):

* **Halftime Adjustments** (Uncommon, 3 AP, PROGRAM): if the team trails when the 1st
  half ends (the score in the first event of period 2), all 8 players get +5 flat power
  (like a perk's, before energy) for the whole 2nd half and every overtime. Set then;
  it stays on after taking the lead. A tie is not trailing.
* **Go-For-It Coach** (Uncommon, 3 AP): a 4th-down offensive play (not a punt, field
  goal, or try) gets +2 yards, and its two players lose no bars that snap
  ([energy.md](energy.md)).
* **Next Man Up / Deep Rotation** (Rare, 3 AP): the offensive / defensive players never
  keep less than 75% of their power from tiredness ([energy.md](energy.md)).
* **Multiple Looks** (Rare, 3 AP): +1 yard per different family the offense has run
  this drive, up to +5 ([plays.md](plays.md)).
* **Identity Offense** (Rare, 3 AP): 6+ owned run plays (Toss Run, Option, Inside Run
  copies in the offensive playbook) give run plays +2 yards; 6+ owned pass plays
  (Screen, Play-Action, Deep) give pass plays +2. Every owned copy counts, wherever it
  is; bonus and energy cards don't. Both can be on.
* **Identity Defense** (Rare, 3 AP): 6+ owned defense calls that stop a run family give
  rival run plays -2 yards; 6+ that stop a pass family give rival pass plays -2. It
  works whatever the current call is, so it reveals nothing about it. Both can be on.
* All of them read public facts only (score, down, the drive's snaps, owned decks and
  upgrades), so they are in the blind estimate (YDS LIVE, every AI offensive choice)
  and resolution alike: estimate = resolution. Nothing new is saved.
* Area tags: Halftime Adjustments is PROGRAM (Team Upgrades popup); Next Man Up, Deep
  Rotation also list in the player popup's coach bonus.
* Rivals value them in yards a game (`_situational_coach_value`): Halftime by
  `HALFTIME_TRAIL_CHANCE` × the 2nd half's share of +5 power for all 8; Go-For-It by
  `FOURTH_DOWN_PLAYS_PER_GAME` × 2; the floors by the power they keep over a
  `FLOOR_DRIVE_SNAPS` drive (nothing for fresh-legged rosters); Multiple Looks by the
  expected different families among a drive's earlier snaps from the deck's shares;
  Identity by its deck counts (0 below 6 of a kind; the rival's run share is taken as
  half for Identity Defense).

## Landing screen

UI only; layout and look in [screens.md](screens.md#shop-depth-chart-and-playbook). A
roster strip under the header (`football_shop_roster.py`): a tall DEPTH CHART button and
eight position tiles in draft order, offense then defense.

* Each tile shows the player's head cropped from their sprite (`player_art.player_head`,
  Transfer gear when signed), the position code, a POWER caption with the power icon, the
  coached power the Depth Chart's MODIFIED view shows (`shop.coached_player_stats` on the
  run roster, fresh) to one decimal (`format_power`; the Depth Chart uses it too), and
  the temporary-upgrade hourglass while one is pending.
* A purchase that raises a tile's power flashes it green with a "+N" chip for
  `POWER_FLASH_MS` (800 ms). A temporary power upgrade (next match only) leaves the
  number and flashes gold "+N NEXT". A coach power upgrade flashes its four tiles.
  Nothing else flashes (`PowerFlashTracker`).
* Focus order: DEPTH CHART, the tiles, the offers, the footer.
* Player-upgrade cards show the portrait, duration icon, position, and an effect row
  (stat icon and nominal value), with no stat or duration words. Coach cards show the
  portrait, side, name, and short line. Play and defense-call cards show their art, the
  positions, the standard yards and clock or the STOPS line, and their variants
  ([match-screen.md](match-screen.md)).
* Only an offer's price button buys (raised or not). Messages after a decision show in
  the bottom bar's note spot.

Player popup (`football_player_popup.py`, 860 × 520), opened by a click or Enter/Space on
a tile:

* Left: position title and "N OF 8 · OFFENSE", the sprite (TRANSFER ribbon and tier line
  when signed), the name, and DRAFTED -> NOW power / volatility / stamina in the Depth
  Chart's colors.
* Right, scrolling when tall (wheel, Page Up/Down, Home/End): the perk (tags, card line,
  full rules); the upgrades (the Depth Chart card back's rows); the coach bonus (the
  side's draft coach and its position modifier, plus owned coach upgrades that change
  that side's player stats).
* Prev/next arrows and Left/Right step through all eight and wrap. Esc, the close button,
  or a click outside close it and return focus to that player's tile.
* It blocks the shop like the Transfer confirm (`popup_open`).
