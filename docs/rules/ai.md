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

The AI goes for two when it holds a Keep Read unused this half and a Toss Run card.

## Drafting

A seeded weighted choice at every difficulty that favors partners of already-drafted
players and perks fitting the coach pair's deck families (`draft_weight`). Drafts and
rosters stay deterministic from their seeds.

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
* Difficulty changes shopping smarts, not AP.

## Shopping (`FootballAIShopPolicy`)

Offers are valued in yards per game × games, and follow the rarity unlocks, so early
rivals buy no Uncommon, Rare, or Very Rare cards.

* Easy picks 40% at random, may stop early (wasted AP), never unlocks or uses Next Day,
  and never sees the Remove One Card offer.
* Standard buys the best value per AP.
* Hard plans each visit (knapsack, Transfers first), uses up to 2 Next Days, values stats
  by their real simulator effect, and trims weak cards.
* Rivals never buy Bye Week or Challenge, and never remove a family's last card or a bonus
  card.
* Each bonus copy is valued for up to two plays a game. Each card already owned with the
  same effect (offensive draw, defensive draw, discard, energy) divides the next one's
  share of it.
* The +1 bar every bonus card gives goes to both teams, so it is not valued. An energy
  card's own bars are valued for its 4 offensive players with `restored_drive_power` at a
  tired moment (the average drive's midpoint plus `ENERGY_CARD_EXTRA_LOST` bars per own
  bar, the AI's play rule).
* Discards are valued low on purpose (`OPPONENT_DISCARD_VALUE`) so the human normally
  picks a defense call from at least two cards.
