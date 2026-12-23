# AI: drafting, shopping, and where the rest lives

Code: `football_ai.py` and its mixins (`football_ai_offense.py`, `_defense`,
`_kicking`), `football_ai_settings.py`, `football_ai_draft.py`, `football_ai_shop.py`.
Spec: [ai-shopping-proposal.md](../ai-shopping-proposal.md).

The game is offline-first against this AI, which controls the side the user is not
controlling.

| AI behaviour | Rules in |
|---|---|
| Play choice, blind estimates, setups | [plays.md](plays.md) |
| Defense calls, habits, Hard's mid-drive change | [defense.md](defense.md) |
| Tired players | [energy.md](energy.md) |
| Bonus cards | [cards-and-hands.md](cards-and-hands.md) |
| Kicks, fourth downs, overtime kicks | [kicks.md](kicks.md) |
| Coin toss | [match-flow.md](match-flow.md) |


## Drafting

A seeded weighted choice at every difficulty (`draft_weight`): a specialist weighs 1.0,
plus 1.0 when its perk fits one of the coach pair's three favored deck families; a Basic
weighs 0.6. A perk whose trigger names one family (`_PERK_TRIGGER_FAMILY`, e.g. Deep
Lock: Deep calls) fits only that family; Inspire fits every family and Sideline Help the
calls that leave the CB out (`_PERK_FAMILIES`); the rest fit every family their owner
plays in. Earlier picks do not change the weights. Drafts and rosters stay deterministic from
their seeds.

## Building a rival (save format 9)

When a match starts, `build_rival(ai_seed, team_id, week, difficulty)` in
`football_ai_shop.py` rebuilds the rival:

1. its draft (`draft_roster`) on its own draft stream;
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
* No new screens: a rival's purchases show only on the field (perk tray TRANSFER tags,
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
* **Saving AP** (plan step 22I). Easy and Standard never save on purpose; their leftovers
  just carry over. Hard has a price for its AP by the shop's own week (`HARD_SAVE_VALUE`,
  yards per AP: 10 before weeks 3-9, 8 before week 10, 6 before week 11; none in weeks 1-2,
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
* War Chest is valued from what the last shop left, and its match power uses the rival's real
  leftover AP (`FootballRivalTeam.coach_power`). Hard with a War Chest adds its worth per AP
  to the saving price, up to 25 AP.
* A Sponsor is worth `FUTURE_AP_VALUE_PER_SHOP` per later shop. Standard and Hard buy a Payday
  card that pays more than its 2 AP at once; Easy only by chance.
* A bigger offensive deck loses Small Playbook's yards (`small_playbook_change`).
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
* A Rare Transfer adds the gap between its perk's worth and the current player's
  (`perk_power`: the plan step 22C power perks and Hot Hand (1.5) by `PERK_POWER`, other
  specialist perks 2.0, Basic 0). Grows Each Week is 0 a snap; instead a Late Bloomer
  Transfer adds half the growth still to come over the horizon ((horizon − 1) / 2), and
  replacing one loses the same.
* Card upgrades (plan step 22G): a copy's value adds its players' extra power in yards a
  snap (2 × `POWER_YARDAGE_MULTIPLIER` × power; No-Tire counted as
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
  family's plain card.
* Plan step 22E (first guesses for step 23): a Grows play adds its yards at
  `AI_GROWS_RUNS` (1) earlier runs of that copy. A call's effect is valued over an average
  six-snap drive with `AI_FIRST_DOWN_SHARE` (0.30) of snaps converting: Stays up at its
  expected count since the last first down (`expected_stays_up_count`, about 1.2),
  Stronger when they convert at the first downs expected so far
  (`expected_first_down_count`, 0.75), Punishes repeats at −4 yards on
  `AI_REPEAT_SHARE` (0.10) of snaps, and Tires the rival by what the rival's
  every-other-snap contributor loses at the bars it drains (`tires_drive_bars`:
  4 / 3½ / 3 bars become 4 / 3 / 2) against the reference offense. Its plain card is
  always worth less, and Tires is worth the most (about 1.6 yards a snap).
* Discards are valued low on purpose (`OPPONENT_DISCARD_VALUE`) so the human normally
  picks a defense call from at least two cards.

## Playing special cards

* Offense stays blind: a play's effect is in its blind estimate, so every difficulty
  sees it. Easy and Standard also add `STANDARD_CARD_EFFECT_WEIGHT` × the effect's
  blind yards (with minus without effects), and late in a half a two-minute card's
  saved seconds count for a trailing team and against a leading one.
* Defense: Easy and Standard break near ties toward a call whose effect is worth more
  (`STANDARD_CALL_EFFECT_WEIGHT` × `expected_call_effect_power`). Hard's matchup score
  reads the real effect at resolution time like any perk; its guess at the human's
  likely play assumes plain cards (no effect, no Grows count), so it never reads which
  copies the human holds. With Read Keys it sees the revealed cards. The 22E calls build over a drive (or drain
  energy), which one snap's score can't see at the drive's start, so Hard adds
  `HARD_CALL_EFFECT_YARDS_WEIGHT` (1.2) × their expected yards a snap
  (`DRIVE_LONG_CALL_EFFECTS` in `football_ai_defense.py`).
* A Grows play needs nothing extra: the played copy's real count is in the blind estimate.
* Card upgrades: the AI plays the best copy of the action it picks
  (`best_copy`, [cards-and-hands.md](cards-and-hands.md)) and scores that copy. Hard's play score includes its copy's Power Upgrade in the blind
  estimate (and No-Tire as power); Easy and Standard add `STANDARD_CARD_EFFECT_WEIGHT` ×
  the copy's upgrade yards. Defense values its own call copy's upgrades the same way
  (Standard: `STANDARD_CALL_EFFECT_WEIGHT` × power; Hard: `HARD_CALL_EFFECT_YARDS_WEIGHT`
  × yards), including Hard's mid-drive change against the copy in force. It never sees
  the human's call or its upgrades.
* Hot Hand and Late Bloomer are drafted by the default rule (their families are every
  family the owner plays in).
