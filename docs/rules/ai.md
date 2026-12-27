# AI: drafting, shopping, and where the rest lives

Code: `football_ai.py` and its mixins (`football_ai_offense.py`, `_defense`,
`_kicking`), `football_ai_settings.py`, `football_ai_draft.py`, `football_ai_shop.py`.
Spec: [ai-shopping-proposal.md](../ai-shopping-proposal.md).

The game is offline-first against this AI, which controls the side the user is not
controlling.

| AI behaviour | Rules in |
|---|---|
| Blind estimates | [plays.md](plays.md) |
| Defense calls, habits, Hard's mid-drive change | [defense.md](defense.md) |
| Tired players | [energy.md](energy.md) |
| Bonus cards | [cards-and-hands.md](cards-and-hands.md) |
| Kicks, fourth downs, overtime kicks | [kicks.md](kicks.md) |
| Coin toss | [match-flow.md](match-flow.md) |


## Choosing a play

Always blind: nothing reads the human's defense call.

* Easy and Standard take the card with the best score, counted in bars of energy
  (`_sensible_play_score`): the lead's bars; +3 (`RIGHT_KIND_BARS`) for a safe play on 3rd or
  4th and 5 or less, or a risky one on 3rd or 4th and 7 or more or 2nd and 12 or more; +1.5
  (`CLOCK_KIND_BARS`) late in the game for a pass when behind or a run when ahead; and ½ bar per
  yard its effect and upgrades add. Easy adds up to 3 random bars to every card
  (`EASY_PLAY_NOISE_BARS`).
* Hard adds the blind estimate's yards, first-down odds, and turnover odds
  (`_hard_play_score`).
* Its own offense perks count when choosing: Easy and Standard add their yards as bars, at least
  `PERK_PLAY_BARS` (0.3) for any that would work now (`_perk_play_bonus`); Hard has them in its
  estimate. No choice reads the human's call or defense perks.
* Its offense head coach counts the same way: Easy and Standard add its yards as bars, Hard has them in
  its estimate. A rival with a **4th Down** coach goes for it on 4th and 5 or less from its own 40 on
  (`COACH_GO_FOR_IT_YARDS`, `COACH_GO_FOR_IT_FROM`; 4th and 2 otherwise). Easy's 4th-down choice stays random.
* With **Same Defense** or **New Defense** a rival is twice as likely (`COACH_CALL_LEAN`) to pick each call
  the coach rewards, at every difficulty, Hard's mid-drive change included. Never certain, so the
  human can't read it.
* It picks from whatever hand it has, so a Big Hand or a Hand Raid needs no special case.
* A two-point try prefers a safe play.

## Drafting

By the human's rules ([perks.md](perks.md#drafting)): three choices with different perks, never a
perk it already has. At every difficulty it takes one of the three at random, weighted toward the
better player (`draft_value`): the three stats at the side's own trade rate. Choices are worth about
the same on purpose, so its picks stay varied. An Iron Man never tires, so more or less stamina than
average counts for nothing. Building toward a plan is step 32. Its two head coaches are random too, one a side from all eight
([shop.md](shop.md#head-coaches)). Drafts and rosters stay deterministic from their seeds.

## Building a rival (save format 9)

When a match starts, `build_rival(ai_seed, team_id, week, difficulty)` in
`football_ai_shop.py` rebuilds the rival:

1. its draft (`draft_roster`) on its own draft stream, and its head coaches on theirs (`"coaches"`);
2. one simulated visit to the real `FootballShop` before each of weeks 1..N-1 for a
   week-N rival (copy ids `ai:<team_id>:...`, default catalogs, 12 AP plus its own +AP
   upgrades). Its pretend games are not played; temporaries expire after each;
3. the week's difficulty offset, then the playoff step ([run.md](run.md)).

* Streams are `stable_seed(ai_seed, team_id, "draft" / "shop" / "policy", ...)` (SHA-256,
  never Python's `hash`). Building reads or advances no other stream (human shop, match,
  deck, bracket, AI decision). So the same inputs always give the same rival, and the
  first k shops of any rebuild are identical.
* The desktop builds it ahead, one shop visit at a time while the shop is idle
  (`FootballGameController.prepare_rival`), so START MATCH doesn't wait.
* Nothing new is saved between weeks. The run records `rival_builder` (1), and a match in
  progress keeps its rival.
* No new screens: a rival's purchases show only on the field (their offense Transfers' helmets,
  Play Log bonus lines), and none reveals its defense call.
* AI-vs-AI bracket games stay decided by the bracket RNG, not team strength.

## Difficulty

* `difficulty_power_offset` in `football_ai_settings.py` gives every rival player a power
  offset. Week 1: Easy −1.0, Standard −0.5, Hard −1.0. It moves linearly to Easy +3.75,
  Standard +0.5, Hard +0.25 by week 3 and holds. (Retuned so the greedy stand-in,
  `measure_football_balance.py --season --proxy greedy`, wins about 75 / 60 / 45%; Easy
  is never the strongest rival in week 1.)
* Difficulty changes shopping smarts, not AP: every rival gets 12 AP a shop, carries over
  what it leaves, and pays 1, 2, 3, ... for Next Days, like the human.

## Shopping (`FootballAIShopPolicy`)

Offers are valued in yards per game × games, and follow the rarity unlocks, so early
rivals buy no Uncommon, Rare, or Very Rare cards. Rivals use the human's shop: the same
prices, slots, five-coach limit, and selling.

* Easy picks 40% at random, may stop early (the AP carries over), never unlocks or uses Next Day,
  and never sees the Remove One Card offer.
* Standard buys the best value per AP, and uses at most 1 Next Day.
* Hard plans each visit (knapsack, Transfers first), uses up to 2 Next Days, values stats
  by their real simulator effect, and trims weak cards.
* A Next Day (Standard and Hard) must leave `NEXT_DAY_AP_LEFT` (3) AP after its price, so
  the 2nd one of a shop needs 5 AP on hand.
* **How much is a buy worth?** Only a card's lead counts, so one player's upgrade is worth
  about 0.6 of what it was before step 24A. `BUY_THRESHOLD`, `UNLOCK_VALUE_PER_SHOP`, and
  `HARD_SAVE_VALUE` were scaled by the same 0.6, so rivals spend as much as they did.
* **Saving AP** (plan step 22I). Easy and Standard never save on purpose; their leftovers
  just carry over. Hard has a price for its AP by the shop's own week (`HARD_SAVE_VALUE`,
  yards per AP: 6 before weeks 3-9, 5 before week 10, 3.7 before week 11; none in weeks 1-2,
  since early buys help the most games). It passes on offers worth less, rerolls first, and
  carries up to `HARD_SAVE_LIMIT` (12) AP; above that it buys whatever helps. Later weeks
  save for the next unlock or a better offer. From
  `LAST_RIVAL_SHOP_WEEK` (12, a rival's last shop) and in week 13 it never saves. The table
  is keyed by the shop's week only, so rebuilds still share their first k shops.
* **Coaches** (plan step 22K) are valued in yards a game for the team's own roster and decks
  (`coach_value`, `_situational_coach_value`), with what one more adds to an owned Coach of
  the Year. With 5, Standard and Hard may sell the weakest (`_coach_swaps`) when the offer is
  worth at least `COACH_SWAP_MARGIN` (1.25) times it to the other four, paying the price less
  the sale. Easy never sells.
* The strategy coaches (plan step 29, `_strategy_coach_yards`) are valued for the deck, perks, and head
  coaches a rival really has: the share of runs or passes, of one lead, of one play or call, Spark Plugs and
  a Big Hand for Card Counter, Pickpockets and a Hand Raid for Empty Hands, Bruisers and a Wear Down for
  Heavy Legs. Copies, Same Leader, Same Defense, and New Defense cards are worth the part of their yards the rest of
  the deck lets them have (`_play_deck_share`, `_call_deck_share`).
* War Chest is valued from what the last shop left, and its match power uses the rival's real
  leftover AP (`FootballRivalTeam.coach_power`). Hard with a War Chest adds its worth per AP
  to the saving price, up to 25 AP.
* A Sponsor is worth `FUTURE_AP_VALUE_PER_SHOP` per later shop. Standard and Hard buy a Payday
  card that pays more than its 2 AP at once; Easy only by chance.
* Rivals have no schedule: Bye Week and Win Streak are worth nothing and never bought.
* `FootballRivalTeam.saved_ap` lists the AP left at the end of each shop.
* Rivals never buy Bye Week, Win Streak, or Challenge, and never remove a family's last card or a bonus
  card.
* Each bonus copy is valued for up to two plays a game. Each card already owned with the
  same effect (offensive draw, defensive draw, discard, energy) divides the next one's
  share of it.
* The +1 bar every bonus card gives goes to both teams, so it is not valued. An energy
  card's own bars are valued for its 4 offensive players with `restored_drive_power` at a
  tired moment (the average drive's midpoint plus `ENERGY_CARD_EXTRA_LOST` bars per own
  bar, the AI's play rule).
* **Big Play** upgrades are valued in power at the side's trade rate (`stat_trade`: 1.5% on offense, 1% on
  defense), like the draft. Hard counts its own lead's Big Play in every play it weighs, through the
  blind estimate; the human's defenders count as average.
* A Transfer is worth its better stats plus `PERK_POWER` (5 power, about a yard a snap) for each
  perk more than the current player has. All 20 perks count the same (plan step 32 changes that).
* **Moneybags and Bounty Hunter for a rival** (plan step 25): `FootballRivalTeam.unspent_ap`, the AP
  its last pretend shop really left, is what its Moneybags counts. Its pretend games are not
  played, so each Bounty Hunter it owns brings a flat `RIVAL_BOUNTY_AP` (1) after every one, about
  what one earns in a real game. Neither changes how it shops.
* Card upgrades (plan step 22G): a copy's value adds its players' extra power in yards a
  snap (`POWER_YARDAGE_MULTIPLIER` × power, for its lead; No-Tire counted as
  `NO_TIRE_POWER_EQUIVALENT`, 1.5 power on a play, and `NO_TIRE_CALL_POWER_EQUIVALENT`,
  0.75 on a call, since a call only costs ¼ bar; first guesses). An upgrade offer is worth the
  best deck-value gain over the owned copies that can take it
  (`_TeamValues.best_card_upgrade`), so a copy that is often the best in hand gains
  most; the rival buys it and upgrades that copy at once. Every difficulty may buy them.
* A special play is valued at its family's value plus what its effect adds over a
  representative season of snaps (`AI_LATE_DOWN_SHARE`, `AI_TWO_MINUTE_SHARE`,
  `AI_RED_ZONE_SHARE`, `AI_BEHIND_SHARE` at `AI_BEHIND_MARGIN`, off-situation snaps
  weighted `AI_OFF_SITUATION_WEIGHT`, saved clock at `AI_CLOCK_SECOND_YARDS`), measured
  with the blind estimate with and without card effects. A special call adds the expected
  value of its effect (`expected_call_effect_power`). Shop values are per card id, against the
  same plain card.
* Plan step 22E (first guesses for step 23): a Grows play adds its yards at
  `AI_GROWS_RUNS` (1) earlier runs of that copy. A call's effect is valued over an average
  six-snap drive with `AI_FIRST_DOWN_SHARE` (0.30) of snaps converting: Stays up at its
  expected count since the last first down (`expected_stays_up_count`, about 1.2),
  Stronger when they convert at the first downs expected so far
  (`expected_first_down_count`, 0.75), Punishes repeats at −4 yards on
  `AI_REPEAT_SHARE` (0.10) of snaps, and Tires the rival by what the rival's
  every-other-snap lead loses at the bars it drains (`tires_drive_bars`:
  4 / 3½ / 3 bars become 4 / 2½ / 1) against the reference offense. Its plain card is
  always worth less, and Tires is worth the most (about 1.6 yards a snap).
* Discards are valued low on purpose (`OPPONENT_DISCARD_VALUE`) so the human normally
  picks a defense call from at least two cards.

## Playing special cards

* Offense stays blind: a play's effect is in its blind estimate, so every difficulty
  sees it. Easy and Standard also add `STANDARD_CARD_EFFECT_WEIGHT` × the effect's
  blind yards (with minus without effects), and late in a half a two-minute card's
  saved seconds count for a trailing team and against a leading one.
* A coach's yards, power, or free energy counts as bars when Easy and Standard pick a play, and is in
  Hard's estimate. Open Field and Bombs Away are left out for Easy and Standard: leaning on runs or passes for a
  bonus that never changes only teaches the other side to stop them. A Draws card is worth a little more
  (`DRAWS_BARS`).
* Defense: with a Film Loop or Disguise a rival is twice as likely to pick the calls it rewards
  (`COACH_CALL_LEAN`), and a Same Defense or New Defense card that would work is 1½ times as likely
  (`CARD_CALL_LEAN`). Nothing else about a call's effect makes a rival more likely to pick it; the call is a weighted
  draw on the plays it stops ([defense.md](defense.md#the-rival-learns-the-humans-habits)). A
  rival's REPEATS calls come only from its normal shopping, never because of what the human does.
* A Grows play needs nothing extra: the played copy's real count is in the blind estimate.
* Card upgrades: the AI plays the best copy of the action it picks
  (`best_copy`, [cards-and-hands.md](cards-and-hands.md)) and scores that copy's upgrades. It
  never sees the human's call or its upgrades.
