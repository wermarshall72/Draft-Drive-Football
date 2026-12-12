# Shop, rarity unlocks, and coach upgrades

Code: `football_shop.py`, `football_shop_models.py`, `football_shop_catalog.py`,
`football_shop_offers.py`, `football_rules.py` (coach-upgrade math). Screens:
`src/ui/football_shop_view.py`, `football_shop_roster.py`, `football_player_popup.py`,
`football_shop_unlock.py`. Layout spec (layout A):
[shop-layout-proposal.md](../shop-layout-proposal.md). Transfers:
[perks.md](perks.md).

## A visit

* Next Day costs 1 AP and rerolls every unlocked offer. It clears same-day purchase
  exclusions for player upgrades and plays/schemes; coach upgrades stay run-unique and
  Remove One Card stays once per visit. It is blocked while a card removal is pending.
* Plays & Schemes slots are separate offers: the shop buys the clicked slot by index,
  and another slot showing the same card stays buyable. A bought card stays in its slot
  as PURCHASED until Next Day or the next visit, like player upgrades.
* Remove One Card is a Rare-labelled service, not a deck card. It is once per visit:
  after it is used, Next Day rerolls and slot unlocks do not offer it again until the
  next visit. A purchase opens the Playbook for exact-copy selection or cancellation.
* The Depth Chart and Playbook reviews are read-only except for that pending-removal
  flow. Keep them tied to the current run's roster, coach assignment, upgrades, and
  owned deck copies.
* Pending (next-match) player upgrades clear only when a match result is recorded, not
  on a Bye Week.

## Rarity unlocks by week

`RARITY_UNLOCK_WEEKS` in `football_shop_models.py`, counted by the shop's
`game_number`, so a Bye Week does not shift it.

| Shop before week | Adds | So these appear |
|---|---|---|
| 1-2 | Common | |
| 3 | Uncommon | Draws, Breather |
| 5 | Rare | Opponent Discard, Water Break |
| 7 | Very Rare | the Draw & Discards, Challenge, Second Wind |
| playoffs | everything | |

* It covers every shop item (player upgrades, plays & schemes with bonus and energy
  cards, coach upgrades, Transfers) in first offers, Next Day rerolls, and new slot
  unlocks.
* Inside the unlocked rarities the weights keep their proportions. Player upgrades,
  coach upgrades, and Transfers use `RARITY_WEIGHTS` over the unlocked rarities that
  have eligible cards. Plays & Schemes rolls `PLAY_SCHEME_RARITY_WEIGHTS` over the
  unlocked rarities only; an unlocked rarity with an empty pool still leaves the slot
  empty.
* Remove One Card ignores the lock. While it can be offered, each Plays & Schemes slot
  first rolls it at `REMOVE_ONE_CARD_CHANCE` (4%, its old share as one of three Rare
  cards), and those 4 points come out of the Rare weight, so with everything unlocked
  the odds are as before.
* Rivals' simulated shops use the same `FootballShop` and schedule.
* Offers already rolled in a saved visit stay as saved. Nothing new is saved (no format
  bump; `rival_builder` stays 1, and a match in progress keeps its rival).

The unlock popup (`football_shop_unlock.py`): when the human opens the shop before week
3, 5, or 7, "UNCOMMON CARDS UNLOCKED", "RARE CARDS UNLOCKED", or "VERY RARE CARDS
UNLOCKED" blocks the shop until closed. Title and border in `rarity_color`, one OK
button; Enter, Esc, or a click outside closes it.

* It is derived from the week (`rarity_unlocking_at`). The shop view remembers it was
  closed for the visit, so the Depth Chart / Playbook round trip does not show it again,
  while Continue or a restart into that visit does.
* Never in other or playoff shops. There is no other reminder of upcoming unlocks.

## Coach upgrades

* Available from the shop before week 4 (after week 3), only the 7 Uncommon ones until
  week 5. The two coach slots cost 4 AP and 6 AP to unlock.
* Named coach upgrades are unique for the run, distinct from draft coaches and
  player-upgrade history. Each team's affect only that team's match snapshot
  (`team_a_coach_upgrades` / `team_b_coach_upgrades`; rivals buy theirs in their
  simulated shopping). Ordinary coach effects last for the run.
* The two +1 future-shop AP upgrades stack to +2 AP and apply only to later shops in the
  same run. They are not offered in the championship shop (week 13), since no later shop
  remains.
* Bye Week is Very Rare (so from the shop before week 7) and costs 6 AP. It is a one-time
  skip: it ends the current shop and skips that regular-season week's game without a
  result or record change. Never offered in a playoff shop. Skipping week 10 ends the
  regular season and seeds the bracket without creating a match.

Effect math:

* Power bonuses apply after player, coach, partnership, energy, and scheme
  calculations. Matching bonuses add and cap at +20%.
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
* Depth Chart power projections exclude energy, partnership, and scheme.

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
  portrait, side, name, and short line. Play and defense-call cards show the type strip,
  the name (two lines at most), position chips side by side, and EST YDS / CLOCK or the
  STOPS family.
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
  that side's player stats); and the partner (position, its player type, ACTIVE when at
  least one owned play or defense call puts both on the field, with the count and
  families; otherwise NOT IN YOUR DECK).
* Prev/next arrows and Left/Right step through all eight and wrap. Esc, the close button,
  or a click outside close it and return focus to that player's tile.
* It blocks the shop like the Transfer confirm (`popup_open`).
