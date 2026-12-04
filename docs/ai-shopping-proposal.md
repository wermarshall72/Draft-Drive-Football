# AI Shopping Parity: Proposal

Status: **approved and implemented** (2026-11-29; every recommendation in §8
accepted, save format 9). §1.7, §2.4 and §6.1-§6.5 come from a throwaway
prototype that built rivals through the real `FootballShop` and patched the
engine in memory (since deleted); §6.7 is the built game, measured with
`scripts/measure_football_balance.py --season`. Two build details differ from
§4: `generate_opponent_roster` stays as the AI-vs-AI form (now a thin wrapper
over `draft_roster` plus the offsets), and the old deck generator lives on in
the measurement script as `legacy_opponent_decks`. The build also fixed the
outcome strip and Play Log crediting every bonus card to the human team.

This is Project plan step 6 in [FUTURE_WORK.md](../FUTURE_WORK.md). The format
follows [transfers-proposal.md](transfers-proposal.md) and
[play-rebalance-proposal.md](play-rebalance-proposal.md).

## 0. Summary

**What changes, in plain words.**

- **Rivals shop, like you.** Before each match, the game quickly replays
  your rival's own pretend season of shopping. It uses the same shop you use,
  with the same offers, rarity odds, prices and rules, and the same AP: 12
  each shop, plus any +AP upgrade the rival bought. A rival can end up with
  stat upgrades, Transfers, coach upgrades, extra plays and defense calls,
  Draw and Discard bonus cards, and trimmed decks.
- **Later rivals are tougher.** A week-2 rival has shopped once; a
  championship rival has shopped twelve times. By the playoffs about three
  in four Standard and Hard rivals have a Transfer, and they own about 7-10
  coach upgrades (§6.5).
- **Difficulty is how well it shops, not how much it gets.** Easy grabs a
  lot at random, wastes AP and never opens coach slots. Standard buys good
  value. Hard plans each visit, rerolls with Next Day when the offers are
  poor, prefers Transfers when they are worth it, builds around its best
  plays, and trims weak cards (§2.3).
- **Rematches are the same team.** A playoff rematch is the team you met in
  the regular season with a few more weeks of shopping, not a new random team
  (§1.5).
- **Old boosts go.** Today's extra deck cards by difficulty and by playoff
  round are removed (shopping replaces them). The playoff +0.25 power per
  round stays.
- **You see nothing new.** There are no new screens. A rival's purchases
  show up only on the field: stronger plays, TRANSFER tags in its perk tray,
  and its bonus cards in the Play Log. Its defense call stays secret; nothing
  bought reveals it (§5).
- **A bit harder overall.** A team that shops the way the Standard AI does
  (our stand-in for you) wins **67.3% / 57.6% / 45.4%** of games against
  Easy / Standard / Hard rivals, against **73.8% / 64.1% / 50.2%** today:
  **6.5, 6.5 and 4.8 points lower**, inside the noise of the 5-point target
  (§6). Wins against today's rivals climb from about 46% early to 87% in the
  playoffs (Standard), because today's rivals never improve. With shopping
  rivals the Standard win rate stays near 57-59% all season.
- **Fast enough.** Building a week-13 rival takes about 55-70 ms on this Mac
  with the planned speed-up (95-105 ms in the unoptimized prototype), under a
  proposed 100 ms budget. That is not noticeable at match start (§1.7).
- **Engine work is modest.** The match already stores Team B coach upgrades.
  The new pieces are a rival builder, the shop policy, side-aware bonus cards
  (Team B may own them), and a save-format bump to 9 (§4, §7).

**Decisions** are numbered in §8 (each with a recommendation); the build plan
is §9.

## 1. How a rival is built

**In short.** When you finish a shop and the match starts, the game builds
your rival from scratch: its own draft (as today), then a quick replay of
that rival's own season of shopping, one shop per week, using the same shop
you use. Everything comes from fixed seeds, so the same rival always comes
out the same, after a save and load too. Nothing new has to be saved.

### 1.1 Inputs

| Input | Where it comes from | Why |
|---|---|---|
| AI seed | `FootballAI.seed` (fixed for the run, already saved) | The run's AI identity. |
| Team id | The scheduled rival (`ai_teams[week - 1]`) or the bracket opponent (`FootballPlayoffTeam.ai_team.team_id`) | Each catalog team gets its own draft and shopping history. |
| Week | The controller's `game_number` (1-13) | How many shops the rival has had (§1.4). |
| Difficulty | The run's `FootballAIDifficulty` | How well it shops (§2.3) and its small power offset (§6.4). |
| Playoff round | `playoff_round_for_game(week)` | Adds `PLAYOFF_POWER_STEP` (+0.25 power per round) after shopping. |

Nothing else feeds in: not the human's roster or record, not the match RNG,
not the AI's running decision stream (`FootballAI._rng`), and not how the
rival's pretend games went. That is what makes a rebuilt rival identical.

### 1.2 What happens, step by step

1. **Draft.** The rival drafts exactly as `generate_opponent_roster` does
   today (seeded coach pair, three-type offers, `draft_weight` choice, the
   draft spread), but on the team's own **draft stream** instead of the AI's
   running stream, and with **no** power offset yet.
2. **Open its shop.** A `FootballShop` for that roster, `game_number = 1`,
   12 AP, the default catalogs, the six-card starter decks with copy ids
   prefixed `ai:<team_id>:` (the human's are `human:`), on the team's own
   **shop stream**.
3. **For each simulated week k = 1 .. S** (S from §1.4):
   1. If k > 1: `complete_match()` (temporary upgrades from the last shop
      expire, as after a human's match) and `open_next_visit(k)` (AP =
      12 + any future-AP upgrades; slot unlocks persist; offers reroll).
   2. The difficulty's policy (§2) buys, unlocks, removes, and uses Next Day
      through the shop's normal methods (`buy_card`, `unlock_slot`,
      `remove_owned_card`, `move_to_next_day`), then `finish()`.
   3. Its pretend game is **not** played: no result, no record, no RNG.
4. **Match team.** The rival takes `shop.match_roster()` (temporaries from
   its last shop included), its two decks, and its owned coach upgrades.
5. **Offsets last.** Add the difficulty offset and the playoff step to every
   player's power (the same numbers and the same additive rule as today,
   applied once at the end so shopping never sees them).
6. Hand that team to `FootballMatchState` as `team_b`, its decks as
   `team_b_*_deck`, and its coach upgrades as `team_b_coach_upgrades`.

### 1.3 Random streams

| Stream | Seed | Used for |
|---|---|---|
| Draft | `stable_seed(ai_seed, team_id, "draft")` | Coach pair, offers, picks, spreads. |
| Shop | `stable_seed(ai_seed, team_id, "shop")` | Everything `FootballShop` draws (offers, rarity, Transfer type and stats). |
| Policy | `stable_seed(ai_seed, team_id, "policy", difficulty)` | Easy's random picks and Standard's small tie-break noise. |

- `stable_seed` hashes the parts with SHA-256 and keeps 64 bits. Python's
  built-in `hash()` of a string changes every time the game starts, so it
  must not be used.
- Each stream is a fresh `random.Random`, used only for this rival. The
  human's shop RNG, the match RNG and its deck RNGs, the bracket RNG, the AI
  decision stream, and the AI-team draw are never read or advanced. (Today
  `generate_opponent_roster` advances the AI decision stream; after this change
  it does not, which is fine because nothing depends on that.)
- One running stream per purpose, used in week order, means the first k
  shops of any rebuild are always the same k shops (§1.5).

### 1.4 How many shops a week-N rival has had

The decided rule says the rival simulates "weeks 1..N-1". The human has a
shop before week 1, so before week N the human has had **N** shops (before
weeks 1..N). Read literally, the rival has had N-1, one fewer than you, and
its last shop is the one before its own week N-1 game, so a temporary upgrade
it buys there has already expired when it meets you.

The prototype measured both readings (§6.3): the literal reading (**N-1 shops, recommended**)
gives Standard 50.8% before tuning; the parity reading (N shops, so the
shop right before week N applies its temporaries to your match) gives 45.8%,
5 points harder again, with every playoff bucket harder still. The
literal rule already makes rivals harder than the target, keeps week 1
exactly a fresh draft (no shop yet), and leaves room for the human's
one-shop head start. **Recommended: keep the literal rule (S = N - 1)**
(§8 #1). Under it a temporary upgrade from a rival's last shop has already
expired, so the policy values temporaries only for its own pretend game; it
still buys some (Easy and Standard), which is harmless waste.

### 1.5 Playoff rivals and rematches

- A playoff rival for week 11, 12 or 13 has shopped through the shop before
  its playoff week (S = 10, 11 or 12 under the recommended reading), then gets
  +0.25 power per round.
- A **rematch** is the same team further along: its draft and its first
  shops are identical to the team you met in the regular season (same team
  id, same streams, same policy), and it has simply kept shopping. Because
  the policy never knows which week it will meet you (it values purchases
  against its own season, §2.1), its week-5 self is exactly the first five
  shops of its week-12 self.
- Reserve teams (never met in the season) are built the same way.
- Rosters and decks still change only through shopping, so a rematch keeps
  its drafted players, coach pair and most of its deck, plus whatever it
  bought since. (Today a rematch is a brand-new random team.)

### 1.6 Real shop rules, and the exceptions

The rival uses the real `FootballShop`, so every rule below holds by
construction: offers and rarity odds (`RARITY_WEIGHTS`,
`PLAY_SCHEME_RARITY_WEIGHTS`), slot unlocks and their costs, Next Day (1 AP,
rerolls, clears same-day exclusions), Transfers from the shop before week 4
with one per position, coach upgrades unique for the run, coach slots from
week 4, the four-card deck minimum, Remove One Card once per visit, the +AP
upgrades (stacking to +2, not in the championship shop), and Bye Week's
regular-season-only rule.

| Exception | Why | Decision |
|---|---|---|
| The rival never buys **Bye Week**. | A rival has no schedule of its own to skip; buying it would only burn 6 AP and end its shop. | §8 #3 |
| The rival never buys **Challenge**. | Challenge rewinds a human play after the human sees the result; the AI has no such moment, and making it challenge would need new simulator rules. | §8 #4 |
| Its catalogs are always the **default** catalogs. | `FootballGameController(shop_catalogs=...)` exists for tests of the human's shop; a rival must not change when a test narrows the human's catalog. | §8 #9 |
| At most **2 Next Days** per visit (Standard 1, Easy 0). | Speed and sense: a few rerolls is what a person does; unlimited rerolls cost time for nothing. | §8 #6 |
| Its pretend games are not played. | Speed (one match is ~0.13 s; twelve would delay match start by 1.5 s) and simplicity: the rival's season record means nothing to you. | §8 #10 |

### 1.7 Speed

**In short.** Building the championship rival (12 simulated shops) takes about
a tenth of a second in the prototype and about half that with one planned
change. It happens once, when you press Finish in the shop, so it is not
noticeable. Proposed budget: **100 ms for a week-13 rival on this Mac**,
with a generous test margin for slower machines.

Measured on this Mac (Apple Silicon, Python 3.12), 30 builds each, week-13
rival:

| Difficulty | Prototype (re-scores after every purchase) | With lazy re-scoring (planned) |
|---|---|---|
| Easy | 54 ms median, 67 ms worst | 30 ms median, 34 ms worst |
| Standard | 95 ms, 105 ms | 54 ms, 58 ms |
| Hard | 103 ms, 113 ms | 69 ms, 81 ms |

- About 90% of the time is spent scoring the deck (`calculate_play_estimate`,
  72 calls per scoring). "Lazy re-scoring" re-scores only at the start of
  each shop day and after a Transfer or coach upgrade; stat upgrades update
  the cheap usage weights instead. Balance numbers in §6 used the prototype
  (re-scoring after every purchase); the lazy version changes only how
  often the card values are refreshed, and its effect must be re-measured on
  the built game (§9 step 9).
- Week 1 builds no shop; a mid-season rival costs about half of week 13.
- If a slower machine ever needs it, the controller can build the next
  rival in the background while the human shops, since the inputs are known
  in advance (§8 #14). The prototype does not need this.

## 2. The rival's shop policy

**In short.** The rival puts a price tag on every offer: "about how many
yards per game does this add, for how many games". Standard buys the best
value for its AP; Hard also plans a whole visit at once, rerolls when the
offers are poor, and trims weak cards from its deck; Easy picks a lot at
random and often walks away with AP left over.

### 2.1 The value of an offer

Every offer is scored in **yards per game, times the games it lasts**. The
pieces are the game's own numbers:

- **Usage of a position.** For each family in the rival's own deck, the share
  of its deck in that family times each contributor's coach and partner
  modifier (`player_contribution_modifier`) and the coach-upgrade power
  multiplier. A position in many of the deck's families, with a good coach
  modifier, counts more. Defense counts the same way from the scheme deck at
  0.6 weight (a call lasts a drive and stops only one family).
- **Power to yards.** One point of power at a contributor is
  `POWER_YARDAGE_MULTIPLIER` = 0.16 yards on that snap; about 42 offensive
  snaps a game per team.
- **Stamina and volatility.** Easy and Standard convert them with the
  draft's overall score (`power + 40 × stamina − 100 × volatility`, the same
  weights the draft and the Transfer reference use). Hard converts them with
  the simulator's real effect: stamina by the fatigue rule (about 0.08 ×
  power per 1.0 stamina over a game), and volatility only lightly (it widens
  the spread around the same average, so it matters much less than the
  overall score suggests).
- **Deck value.** The rival scores each of its cards by its expected yards
  per snap against a fixed reference opponent (`calculate_play_estimate`,
  averaged over the six defense calls; turnovers cost 25 yards). Named cards
  in a family differ by base yards. Because the AI picks the best card in
  its hand, a deck's value is the expected best of a three-card hand
  (offense) and of a two-card hand (defense, at 0.6 weight).
- **Horizon.** A permanent purchase counts for the games left in the rival's
  own season (to week 13), capped by difficulty (Easy 3, Standard 5, Hard 8);
  a temporary one counts once. The rival never knows which week it will meet
  you, so its choices do not depend on it (§1.5).

### 2.2 How each offer type is scored

| Offer | Value | Notes |
|---|---|---|
| Permanent stat upgrade | stat change (in power terms) × usage × 0.16 × 42 × horizon | Capped stamina (100%) and volatility (0%) count only what applies. |
| Temporary stat upgrade | same, × 1 game | Twice the stat for 2 AP instead of 3, so it wins only when the horizon is short (late season). Under the recommended N-1 rule a rival's temporaries never reach your match (§1.4). |
| Rare Transfer | (rolled stats − the current player's run stats) in power terms × usage × horizon, + 2 power if the current player is Basic (gains a perk), − the value of any pending temporaries lost | Lost permanent upgrades are already counted, because it compares against run stats. |
| Very Rare Transfer | as Rare, + 3 power for the big-moment perk | 3 power ≈ the measured perk effect (transfers-proposal §8.3). |
| Two-Minute Drill / Front Seven Film | 5% of each contributor's power × usage | The strongest coach upgrades for most rosters. |
| Rhythm Install / Disguise Package | 15% less volatility, through the stat weights | Standard likes them more than Hard (volatility weights). |
| Fourth-Quarter Conditioning / Iron Lungs | +0.10 stamina (capped) through the stat weights | |
| Vertical Threat | 10% of Deep Pass yards × the deck's Deep Pass share | Worth more to a pass-heavy deck. |
| Option Fit Clinic | 10% of Option yards × its Option-call share × 1/6 | Small. |
| Ball-Security Clinic, Field-Goal Lab, Clean-Pocket Protection, return lanes, Tempo Install | small fixed estimates (0.5-6 yards a game) | Fillers when nothing better is affordable. Huddle Up is worth 0. |
| Booster Club Drive / Facilities Fund | 10 per later shop (one AP a shop, valued at what AP usually buys) | Bought early or not at all; nothing once at +2. |
| Bye Week, Challenge | never | §1.6. |
| Play | gain in the offense's expected-best-of-three × 42 × horizon | Strong families gain; a 4th copy of one family gains little. |
| Scheme | gain in the defense's expected-best-of-two × 0.6 × 42 × horizon | |
| Offensive / Defensive Draw (and & Discard) | the gain of one extra card in hand for the rest of that drive (or a rival call lost until halftime) × the plays a game the copy adds (each copy is once per half, so at most two), with each card already owned with the same effect dividing the next one's share by 1 + that count; discards valued low so the human normally keeps two defense calls | Superseded 2026-11-29 by the once-per-half limit (was: × how often it is drawn, divided by (1 + bonus cards already owned)); see `bonus_plays_per_game`. |
| Remove One Card | the deck-value gain of removing its weakest named card | Never removes a family's last card (keeps a lean scoutable but not one-dimensional); bonus cards are never removed. |
| Slot unlock | a fixed value per later shop (coach slot 1: 25, coach slot 2: 15, player slot 4: 6, play slots 5/6: 3/2) × up to 6 shops | Easy never unlocks. |
| Next Day | used when nothing left is worth buying and at least 4 AP remain | Hard up to 2 a visit, Standard 1, Easy never. |

The buy rule compares **value per AP** against a threshold (Standard 4,
Hard 3). These dials are the policy; §6.4 lists the ones that moved
balance.

### 2.3 Difficulty: how well it shops

| | Easy | Standard | Hard |
|---|---|---|---|
| Picks | 40% of picks are a random affordable offer; the rest best value with heavy noise (×0.5-1.5) | Best value per AP with light noise (×0.85-1.15) | Plans the whole visit: the best set of visible offers within its AP (a small knapsack), Transfers first |
| Stops early | 30% chance after each purchase: AP is wasted | Stops when nothing is worth 4 per AP | Never leaves useful AP: once rerolls are spent it buys anything with value |
| Stat sense | Overall-score weights | Overall-score weights | Real simulator effects (power first) |
| Horizon cap | 3 games | 5 games | 8 games |
| Next Day | never | 1 per visit | up to 2 per visit |
| Unlocks | never | when the value is there | when the value is there |
| Remove One Card | never | when it raises deck value | when it raises deck value (trims weak families) |
| Saves for Transfers | no | no | yes, within the visit (the knapsack prefers a 4-6 AP Transfer to several small buys when it is worth more) |
| Power offset | 0 (today −0.5) | −1.5 (today 0) | −2.5 (today +0.5) |

AP does not change with difficulty: every rival gets 12 AP a shop plus any
future-AP upgrades it bought, like you. "Saving AP between shops" is not a
shop rule yet (Project plan step 10), so no rival carries AP over.

### 2.4 Examples

**In short.** One catalog team (seed 11, `team03`, the same draft at every
difficulty) at weeks 4, 8 and 13 under the tuned dials (§6.4), so 3, 7 and
12 shops. "Raw power" is the average of its eight players before the
difficulty offset (today's rivals average about 53.5 before the offset at
every week). Its draft: Vertical Architect QB, Orbit Runner RB, Route
Technician WR, **Basic O-line**, Interior Rusher DL, Nickel Rover LB, Trail
Corner CB, Range Safety S.

| Rival | Shops | Bought (count by kind) | Wasted AP | Raw power | Transfers | Coach upgrades | Offense deck | Defense deck |
|---|---|---|---|---|---|---|---|---|
| Easy, week 4 | 3 | 3 permanent, 5 temporary stat; 3 bonus (Opponent Discard, Defensive Draw, Offensive Draw) | 11 | 53.2 | none | none | 9: the basic six + 3 bonus | 6: the basic six |
| Easy, week 8 | 7 | 5 permanent, 6 temporary; 5 bonus; 2 schemes | 43 | 53.2 | none | none | 11 (3 Defensive Draws) | 8 |
| Easy, championship | 12 | 11 permanent, 12 temporary; 5 bonus; 3 schemes; 1 play; 1 removal | 67 | 54.9 | none | none (never opens a coach slot) | 12 | 8 |
| Standard, week 4 | 3 | 5 permanent, 3 temporary; Pitch Sweep; Defensive Draw; Next Day once; 2 slot unlocks | 2 | 53.8 | none | none (slots open only from week 4) | 8: Toss Run ×2 lean | 6 |
| Standard, week 8 | 7 | 8 permanent, 9 temporary; 3 schemes (Cover Two Shell, Quarters ×2); 1 play | 4 | 54.2 | none | Fourth-Quarter Conditioning, Two-Minute Drill, Disguise Package | 8 | 9: Deep Pass ×4 |
| Standard, championship | 12 | 14 permanent, 15 temporary; 4 schemes; 2 plays; 2 bonus | 10 | 54.9 | none | 9: the three above + Kickoff and Punt Return Lane, Vertical Threat, Ball-Security, Rhythm Install, Front Seven Film | 10: Toss Run ×3 | 10: Deep Pass ×5 |
| Hard, week 4 | 3 | 4 permanent (O-line, Safety, LB power; QB stamina), 1 temporary; Quarters Coverage, Cover Two Shell; Pitch Sweep; Defensive Draw, Offensive Draw & Discard; 2 Next Days | 2 | 54.1 | none | none | 9: Toss Run ×2 | 8: Deep Pass ×3 |
| Hard, week 8 | 7 | 8 permanent, 2 temporary; 4 schemes; 2 plays; 3 bonus; 4 Next Days | 3 | 54.6 | none | Kickoff and Punt Return Lane, Disguise Package, Front Seven Film, Two-Minute Drill | 11: Toss Run ×3 | 10: Deep Pass ×5 |
| Hard, championship | 12 | 12 permanent, 5 temporary; **Very Rare D-line Transfer (Havoc End, 62/7%/65%)**, **Rare RB Transfer (Gap Runner)**; 6 plays; 5 schemes; 3 bonus; 11 Next Days | 3 | 57.2 | 2 | 10, including both +AP upgrades | 15: runs 9 of 12 named | 11: Deep Pass ×6 |

What the examples show:

- **Easy** spends a lot on temporary and volatility upgrades, piles up Draw
  cards, and wastes 5-6 AP a shop. By the championship it is barely stronger
  than its draft.
- **Standard** spends almost everything, opens all four extra slots, and
  picks up coach upgrades from week 4. It values volatility and stamina by
  the overall score, so a lot of AP goes there.
- **Hard** puts its AP into power where its deck uses it and into its best
  coach upgrades. It buys the two +AP upgrades mid-season, rerolls often,
  and at the championship signs two Transfers (the Very Rare one replacing an
  already upgraded D-line). It builds a run-heavy offense around its RB and
  QB.
- Both Standard and Hard **lean their defense deck toward Deep Pass stops**
  (Quarters Coverage, Cover Two Shell), because that call's contributors (S +
  CB) are this team's best defenders. You can't see the lean directly, but
  your blind "YDS LIVE" numbers already weight their calls by their owned
  defense deck, so a Deep Pass card will read a little lower against them.

## 3. AI bonus cards in a match

**In short.** Today a rival never owns a bonus card, and the AI's code
assumes every offensive card is a play. With shopping it can own Draw and
Discard cards, so it needs a rule for playing them.

- **When:** at the start of any of its offensive play decisions, if a bonus
  card other than Challenge is in its offensive hand and more than 10
  seconds remain in the period, the AI plays it first (one at a time; then it
  chooses its play as today). Draw cards only help, and each bonus card
  replaces itself, so holding one never pays off. Hard keeps the same rule;
  a smarter clock rule can come later.
- **How:** `resolve_bonus_card` becomes side-aware for the non-Challenge
  cards (today it is Team A only): the acting team's offensive hand, its
  replacement and extra draw, and Opponent Discard on the other team's
  defensive hand, with the same 10-second clock cost and the same event
  record. Challenge stays human-only.
- **AI play choice:** `_hand_plays`, `choose_conversion_card` and the Keep
  Read check skip bonus cards in the hand (today they would crash on one). A
  hand holding only bonus cards falls back to the basic run, as the human's
  does.
- **What Opponent Discard does on AI offense:** it removes a random card
  from your defensive hand while you are on defense. Your call for the drive
  is already made, so it changes only a Green Dog swap and your choice at the
  next drive start after the hand reset; that is why the policy values it
  near zero alone.

## 4. Engine changes

**In short.** One new engine module builds rivals; the shop learns to keep
an AI team's card ids apart; the simulator already supports Team B coach
upgrades, so the controller only has to pass them; bonus cards become
playable by either side.

| Area | Change |
|---|---|
| New `src/engine/football_ai_shop.py` | `stable_seed`, `FootballRivalTeam` (roster, two decks, coach upgrade effects, a purchase summary for tests and measurement), `build_rival(ai_seed, team_id, game_number, difficulty)` (§1.2), and the policy (`FootballAIShopPolicy` per difficulty, §2). No UI imports. Pure function of its inputs. |
| `FootballShop` | A `deck_owner` keyword (default `"human"`) used for the starter-deck prefix and purchased copy ids (`human:purchased:N` today, `ai:<team_id>:purchased:N` for a rival). Nothing else changes; the AI uses the public methods plus two read-only helpers the policy needs (`unlock_availability(section, slot)` and the unlock cost table, today private). |
| `FootballAI.generate_opponent_roster` | Becomes the draft step: takes the draft stream (`rng=`) and no longer applies offsets (the caller adds them at the end). The **`transfers=` hook and `FootballTransferPick` are retired**: shop-bought Transfers go through `FootballShop.buy_card` like the human's, so a second path would only drift. The measurement script keeps its own `--transfers` patch. |
| `FootballAI.generate_opponent_decks` | Removed from match setup (shopping replaces the difficulty extra cards and the playoff `bonus_cards`, as decided). `PLAYOFF_EXTRA_CARDS_PER_ROUND` is retired; `PLAYOFF_POWER_STEP` stays. Keep the old function only inside `scripts/measure_football_balance.py` for the "today" baseline. |
| `FootballGameController._start_match` | Calls `build_rival(...)` with the rival's team id and week; passes `team_b_coach_upgrades=rival.coach_upgrades`. The human's side is unchanged. |
| `FootballMatchState` / simulator | **Already support Team B coach upgrades**: the field `team_b_coach_upgrades` exists, is saved, and every coach-upgrade read (estimates, fatigue, field goals, block chance, returns, clock) picks the offense's or defense's list by side. The build adds tests that each kind works for Team B. |
| `FootballMatchSimulator.resolve_bonus_card` | Side-aware for non-Challenge cards (§3); Challenge stays Team A only. |
| `FootballMatchSimulator._initialize_decks` | Accept bonus cards in Team B's offensive deck (today only Team A's may hold them; a Team B bonus card raises "Offense deck contains an unknown card"). A Team B Challenge card stays invalid. |
| `FootballAI` | `choose_bonus_card(state) -> copy_id | None`; bonus cards skipped in play and conversion choice (§3). |
| `FootballGameController._advance_match` | At an AI offensive decision, play `choose_bonus_card` first if it returns a card. |
| Bracket (`football_playoffs.py`) | **Unchanged**: AI-vs-AI games stay decided by the bracket RNG from seeds, not team strength (§8 #7). |

**Why the bracket stays seed-based.** Feeding team strength in would mean
building the other six playoff teams each round (about 0.3 s of extra
work at the moment a result is recorded) and would change the bracket RNG's
draws, which changes every existing playoff run's results. The bracket is a
backdrop; the matches you play are where rival strength matters.

## 5. Secret defense and what you see

**In short.** Nothing new leaks. A rival's purchases show up only where its
players, cards and perks already show up.

### 5.1 Where a rival's purchases become visible

| Purchase | Where you can see it | Reveals the AI's call? |
|---|---|---|
| Stat upgrades | Nowhere directly; its plays gain more and stop more. Your "YDS LIVE" numbers and card tooltips already use the rival's real roster, so they are a little lower against a stronger defense. | No: the blind estimate averages over its calls as today. |
| Transfers | Its perk tray entries carry the TRANSFER tag (already drawn for either team, `football_match_perks.py`), and a Very Rare perk's callouts appear like any rival perk. Rival players have no sprites today, so there is no gear to draw yet; when rival sprites exist they use `player_art.transfer_gear` like yours. | No: none of the eight Very Rare perks depends on the call (transfers-proposal §4.3). |
| Coach upgrades | Nowhere: no screen lists a rival's coach upgrades, and coach upgrades write no callouts or Play Log lines. | No (see 5.2). |
| Plays | Its played cards, as today; the scouting line counts its whole owned offensive deck, so a bought lean shows there. | No: offense only. |
| Schemes | Never shown, as today. Your blind estimate already weights its calls by its owned scheme deck. | No: the deck weighting is today's rule. |
| Bonus cards | Its Play Log line and outcome strip when it plays one ("<RIVAL> PLAYED OFFENSIVE DRAW"), its face-down hand counts changing, and an Opponent Discard taking a card from your defensive hand. | No: none names or depends on its call. |

### 5.2 Checks for each hidden rule

- **Coach upgrade keyed to the call.** Option Fit Clinic cuts Option yards
  only when the rival's call is Option-family, that is, only when your Option
  is stopped. It writes no callout, Play Log line, or `perk_effects` text;
  the only trace is the yardage, which already includes the stop. Your blind
  estimate folds it in as a weighted average over the rival's calls (it is
  computed by `calculate_match_play_estimate` per call), so it does not depend
  on the real call. The build adds a test that the blind estimate with a
  Team B Option Fit Clinic is the same for every active call.
- **Other coach upgrades.** Power, volatility, stamina, Vertical Threat,
  Ball-Security, kicking and return upgrades do not depend on the call.
- **Coach perks.** The Coverage, Pressure / Blitz and Run Stop lines stay
  filtered by `SCHEME_KEYED_COACH_EFFECT_PREFIXES` (unchanged).
- **Player perks.** A Rare Transfer brings a drafted perk, which is already
  classified by `scheme_keyed_defense`; a Very Rare perk never is. Tray,
  callouts and Play Log keep using `shown_activations`.
- **Bonus cards.** Defensive Draw adds a scheme to the rival's defensive
  hand; only the face-down count changes. The AI's call itself still is never
  shown.
- **Green Dog.** A rival that holds more schemes (Defensive Draw) still swaps
  with "CHANGED THEIR DEFENSE" only.
- The build adds one end-to-end test: a rival with every coach upgrade,
  bonus cards and Transfers plays a seeded match against a human, and no
  outcome, strip, Play Log, tooltip or replay text contains its call or family
  (extending the existing secret-defense tests).

## 6. Balance

**In short.** Measured with a stand-in for you (a team that drafts and
shops like the Standard AI), today's rivals are beaten more and more as you
upgrade: from about 46% early in the season to 87% in the playoffs against
Standard. Shopping rivals keep up: against Standard you win about 57-59%
in every part of the season. After tuning, you win **6.5, 6.5 and 4.8
points less often** against Easy, Standard and Hard than today, which meets
"a bit harder" (about −5) within the measurement noise.

### 6.1 Method

`scripts/measure_football_balance.py` today plays two freshly generated AI
teams with week-1 decks, so it cannot show a season. The prototype adds a
**human proxy** and plays a whole schedule:

- **The proxy (Team A)** drafts with the AI's Standard draft (on its own
  seed) and then shops before every week with the **Standard policy**
  through the real human `FootballShop` (human copy ids, Team A coach
  upgrades), with no difficulty offset. It is a reasonable, not expert,
  shopper. It plays with the Standard match AI and plays its Draw and
  Discard bonus cards by the §3 rule (it never buys Challenge or Bye Week).
- **Each sample run** builds one proxy and then plays one game in **every
  week 1-13** against that week's rival (weeks 11-13 at the playoff power
  step; a playoff rival is a seeded pick of a season team, so some are
  rematches). A week's game is played whatever happened before it, so the
  numbers are "your chance of winning that week's game", not "your chance of
  reaching it".
- **Today's rivals:** `generate_opponent_roster` and
  `generate_opponent_decks(week, bonus_cards=round)` exactly as
  `_start_match` uses them. **Shopping rivals:** §1-§2.
- **Same seeds everywhere:** the proxy, its shops, and every match seed are
  identical between "today" and "shopping", so the difference between rows
  is mostly the rivals (common random numbers).
- 100 runs × 13 weeks = **1,300 games per difficulty per row**; a win rate is
  good to about ±2.5 points (95%), a week bucket to about ±5.
- "Yards/snap" counts offensive plays only (no kicks); "snaps" are both
  teams' offensive plays per game.

### 6.2 Before and after (tuned dials, §6.4)

| Rival difficulty | Row | All weeks | Weeks 1-3 | 4-6 | 7-10 | Playoffs 11-13 | Points you; rival | Yards/snap you; rival | Snaps/game |
|---|---|---|---|---|---|---|---|---|---|
| Easy | today | 0.738 | 0.547 | 0.633 | 0.805 | 0.943 | 19.1; 9.0 | 6.59; 5.03 | 70.5 |
| Easy | **shopping** | **0.673** | 0.557 | 0.610 | 0.705 | 0.810 | 14.7; 9.4 | 6.41; 5.59 | 63.0 |
| Standard | today | 0.641 | 0.463 | 0.520 | 0.693 | 0.870 | 16.7; 10.8 | 6.50; 5.14 | 70.7 |
| Standard | **shopping** | **0.576** | 0.573 | 0.563 | 0.588 | 0.577 | 14.4; 11.9 | 6.33; 5.69 | 67.1 |
| Hard | today | 0.502 | 0.307 | 0.360 | 0.583 | 0.733 | 14.3; 13.8 | 6.14; 5.71 | 70.8 |
| Hard | **shopping** | **0.454** | 0.567 | 0.480 | 0.440 | 0.333 | 11.0; 12.8 | 5.94; 6.51 | 60.1 |

Change in your win rate: Easy **−6.5**, Standard **−6.5**, Hard **−4.8**
points (target about −5).

Reading it:

- **Season shape.** Against today's rivals the proxy's win rate climbs about
  40 points from week 1 to the playoffs, because only you improve. Shopping
  rivals improve too: Standard is flat, and Hard gets harder as the season
  goes on (57% early, 33% in the playoffs), which is the "tougher as the
  season goes on" goal.
- **Early weeks are easier than today**, most of all on Hard (31% → 57%
  wins in weeks 1-3). Today's Hard week-1 rival has +0.5 power and two extra
  cards; a shopping Hard rival in week 1 has no shop yet and the new −2.5
  offset. See §8 #13.
- **Scoring and snaps.** Points per game drop by 1-4 (mostly yours: rivals
  defend better), and snaps drop from about 71 to 60-67 because rivals now
  play bonus cards, which cost 10 seconds of clock each. Fewer snaps make
  matches slightly shorter, so the 15-30 minute run goal is not at risk;
  the extra Play Log lines for rival bonus cards add no decisions.
- "Snaps" here (about 71) are lower than the harness's week-1 figure (about
  84) because the proxy itself plays bonus cards.

### 6.3 Before tuning, and the shop-count reading

The same method with today's power offsets (Easy −0.5, Standard 0, Hard +0.5)
and bonus cards valued in full:

| Row | vs Easy | vs Standard | vs Hard | Snaps/game (Std) |
|---|---|---|---|---|
| Today's rivals | 0.738 | 0.641 | 0.502 | 70.7 |
| Shopping, parity reading (N shops) | 0.705 | 0.458 | 0.254 | 62.3 |
| Shopping, literal reading (N-1 shops) | 0.712 | 0.508 | 0.299 | 63.1 |

Untuned, shopping makes Standard 13 points and Hard 20 points harder: a
shopping rival is worth much more than today's few extra cards.

### 6.4 The tuning dials

| Dial | Today | Tested | **Proposed** | Effect |
|---|---|---|---|---|
| Shop count | — | N, N-1 | **N-1** (literal) | N is about 5 points harder again (§6.3). |
| Easy power offset | −0.5 | −0.5, 0.0 | **0.0** | Easy shops so loosely that it needs no handicap. |
| Standard power offset | 0.0 | 0.0, −1.0, −1.5 | **−1.5** | 0.508 → 0.541 → 0.576. |
| Hard power offset | +0.5 | +0.5, −1.5, −2.5 | **−2.5** | 0.299 → 0.409 → 0.454. |
| Bonus-card value (rivals only) | — | 1.0, 0.5 | **0.5** | Fewer rival Draw cards: snaps 63 → 67 vs Standard, about +1 win point for you. |
| Playoff power step | +0.25 / round | +0.25 | **+0.25** (kept, as decided) | — |
| Policy thresholds, horizons, Next Day caps | — | §2.3 values | §2.3 values | Not tuned; they define each difficulty's shopping. |

Middle step ("−1.0 / −1.5" for Standard / Hard, 780 games): 0.686 / 0.541 /
0.409. The proposed row was measured twice, at 780 and 1,300 games
(0.686 / 0.592 / 0.462 and 0.673 / 0.576 / 0.454); the table above uses the
larger sample.

In plain words: after the change, a Hard rival's players start 2.5 power
below its draft (Standard 1.5), but it shops so well that it is still the
toughest, and it catches up with your upgrades during the season. A
"−2.5" offset is the handicap that buys the rival its shopping smarts; it is
not visible anywhere.

### 6.5 Rival purchases by week (tuned dials)

Share of rivals with at least one Transfer / average Transfers / average
coach upgrades owned, by the week you meet them (100 per cell):

| Week | 1-3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Easy | 0% / 0 / 0 | 0% / 0 / 0 | 9% / 0.1 / 0 | 19% / 0.2 / 0 | 25% / 0.3 / 0 | 30% / 0.3 / 0 | 42% / 0.5 / 0 | 49% / 0.7 / 0 | 51% / 0.7 / 0 | 52% / 0.7 / 0 | 62% / 0.9 / 0 |
| Standard | 0% / 0 / 0 | 0% / 0 / 0 | 8% / 0.1 / 0.6 | 21% / 0.2 / 1.4 | 33% / 0.4 / 2.6 | 35% / 0.4 / 3.6 | 50% / 0.7 / 4.8 | 62% / 0.8 / 5.7 | 72% / 1.1 / 6.6 | 69% / 1.0 / 7.5 | 79% / 1.3 / 8.1 |
| Hard | 0% / 0 / 0 | 0% / 0 / 0 | 13% / 0.1 / 0.4 | 33% / 0.4 / 1.6 | 40% / 0.5 / 3.3 | 54% / 0.6 / 4.6 | 61% / 0.9 / 6.2 | 74% / 1.1 / 7.1 | 76% / 1.3 / 8.3 | 78% / 1.4 / 9.1 | 83% / 1.5 / 9.7 |

Week 4's rival has had shops before weeks 1-3 only, so no Transfer or coach
slot was open yet. Easy never opens a coach slot (§8 #16), so it never owns a
coach upgrade.

### 6.6 What still needs measuring on the built game

- Re-run §6.2 with lazy re-scoring (§1.7) and the built bonus-card rule.
- A human playtest (Project plan step 7). The proxy shops like Standard; a
  strong human gains more over the season than the proxy, and a new player
  less. Earlier playtests showed sims understating a human, so do not ease
  difficulty from these sims alone.

### 6.7 The built game

`scripts/measure_football_balance.py --season --runs 100 --workers 8`
(`--rivals legacy` for today's rivals), 1,300 games per difficulty. The proxy
now shares the built policy (lazy re-scoring, bonus cards at 0.5 weight), so
its absolute win rates are higher than the prototype's; the change is what
counts.

| Rival difficulty | Row | All weeks | Weeks 1-3 | 4-6 | 7-10 | Playoffs | Points you; rival | Yards/snap you; rival | Snaps/game |
|---|---|---|---|---|---|---|---|---|---|
| Easy | legacy | 0.824 | 0.663 | 0.760 | 0.897 | 0.950 | 23.1; 8.7 | 6.86; 4.86 | 76.2 |
| Easy | shopping, flat offsets | 0.772 | 0.610 | 0.763 | 0.823 | 0.877 | 18.0; 8.4 | 6.55; 5.33 | 67.1 |
| Easy | **shopping, eased offsets** | **0.787** | 0.677 | 0.773 | 0.807 | 0.883 | 18.3; 8.2 | 6.57; 5.29 | 67.7 |
| Standard | legacy | 0.725 | 0.497 | 0.647 | 0.815 | 0.913 | 20.1; 11.0 | 6.71; 5.02 | 77.0 |
| Standard | shopping, flat offsets | 0.682 | 0.673 | 0.670 | 0.715 | 0.657 | 17.9; 11.7 | 6.58; 5.56 | 72.3 |
| Standard | **shopping, eased offsets** | **0.664** | 0.597 | 0.670 | 0.715 | 0.657 | 17.7; 12.0 | 6.56; 5.58 | 72.3 |
| Hard | legacy | 0.575 | 0.340 | 0.457 | 0.660 | 0.813 | 17.2; 14.2 | 6.40; 5.57 | 77.5 |
| Hard | shopping, flat offsets | 0.532 | 0.563 | 0.653 | 0.510 | 0.410 | 13.7; 12.9 | 6.21; 6.20 | 64.4 |
| Hard | **shopping, eased offsets** | **0.508** | 0.460 | 0.653 | 0.510 | 0.410 | 13.3; 13.2 | 6.18; 6.22 | 64.4 |

**Flat offsets** (the first build) applied Easy 0 / Standard −1.5 / Hard −2.5
in every week. A week-1 rival has not shopped yet, so the offsets alone
ordered the difficulties backwards there: in weeks 1-3 Easy (you won 61%)
played harder than Standard (67%), and Hard (56%) was much easier than
before (34%). Later weeks were in order. **Eased offsets** (the
build now) start each difficulty at its week-1 value and move linearly to the
tuned value by week 3 (`difficulty_power_offset` in `football_ai.py`):

| Week | Easy | Standard | Hard |
|---|---|---|---|
| 1 | −1.0 | −0.5 | −1.0 |
| 2 | −0.5 | −1.0 | −1.75 |
| 3 and later | 0 | −1.5 | −2.5 |

Now your win rate falls from Easy to Standard to Hard in every week bucket
(weeks 4-6: Standard 67.0% and Hard 65.3%, inside the noise). Change from the
legacy rivals: Easy **−3.7**, Standard **−6.1**, Hard **−6.7** points (target
about −5 ± 1.5). Weeks 4 onward are unchanged from the flat build.

Tuning notes (same 1,300 games each; week-1 values Easy / Standard / Hard,
then the week the tuned value is reached):

| Week 1 | Tuned from | Easy | Standard | Hard | Hard weeks 1-3 |
|---|---|---|---|---|---|
| −0.5 / 0 / +0.5 | week 4 | −5.0 | −6.5 | −8.3 | 0.390 |
| −1.0 / −0.5 / 0 | week 4 | −3.6 | −5.6 | −7.2 | 0.437 |
| −1.0 / −0.5 / −0.5 | week 4 | −3.6 | −5.6 | −6.8 | 0.453 |
| −1.0 / −0.5 / −0.5 | week 3 | −3.7 | −6.1 | −7.0 | 0.443 |
| **−1.0 / −0.5 / −1.0** | **week 3** | **−3.7** | **−6.1** | **−6.7** | 0.460 |

Hard stays about 0.2 points past the band. The early ramp barely moves it
(the last four rows are within noise of each other, about ±3 points for a
300-game bucket); the rest of the gap is weeks 4 onward, and easing the
tuned Hard offset would put Hard's weeks 4-6 above Standard's. Week-1 Hard
equals week-1 Easy in power (same draft, same offset); Hard is harder there
only through its in-match play, and from week 2 through its shopping.
Rival ownership by week matches §6.5 (Hard: 83% own a Transfer and 9.7 coach
upgrades at the championship). Week-13 build time: Easy 30 ms, Standard 52
ms, Hard 71 ms median (87 ms worst), inside the 100 ms budget. Easy rivals
never use Remove One Card (§8 #5); before that fix, Easy's random pick
could choose it.

## 7. Saves

**In short.** A rival is rebuilt from things the save already has (the AI
seed, the run's team list, the week, the difficulty, the bracket), so nothing
new has to be stored between weeks; a match in progress already stores the
whole rival. The proposal still bumps the format to 9 and records which
rival builder a run uses, so a later rule change can keep older runs
consistent.

### 7.1 What is saved

| Moment | What rebuilds the rival | New data |
|---|---|---|
| Draft, shop, between weeks | Nothing yet: the rival is built when the match starts, from `ai.seed`, `ai_teams`, `game_number`, `difficulty`, and `playoffs` (for the bracket opponent), all saved today. | none |
| Mid-match | The simulator save already holds `team_b` (players with their `transfer` flag and rolled stats), all four deck states, and `team_b_coach_upgrades`. The rival is not rebuilt. | none |
| Run envelope | Version 9 adds `"rival_builder": 1` to the run payload (1 = shopping history; validated, unknown values raise `UnsupportedSave`). | one integer |

### 7.2 Version 9 and the migration

- `CURRENT_SCHEMA_VERSION` 8 → 9. `_migrate_8_to_9` (dict-only) adds
  `"rival_builder": 1` to the run payload and changes nothing else.
- **A run saved by version 8:**
  - mid-match: the match goes on with the rival it already has (built the
    old way), card for card;
  - between weeks or mid-shop: the next rival is built the new way. A rival
    you meet again in the playoffs is rebuilt from its new history, not
    from the old random roster you played (the old one was never saved, and
    rebuilding it would need the AI stream as it stood then).
- A restored version-9 run continues exactly like an uninterrupted one,
  because the rival depends only on saved inputs, and building it advances
  no saved stream.
- A version-9 save opened by an older build is refused as "newer" (existing
  behavior; never overwritten or deleted). A damaged save is moved aside as
  today.
- **Why record `rival_builder` at all** (§8 #12): when the policy or the
  catalog changes in a later version, a run in progress would otherwise meet
  differently built rivals after updating. With the tag, that later change
  can decide on purpose (keep the old builder for old runs, or migrate them
  forward). The alternative is no bump, since nothing new is strictly needed.
- Tests: an 8 → 9 fixture loads and plays on identically mid-match; a
  version-8 run between weeks builds its next rival with the new builder; a
  save and load just before `finish_shop` builds the identical rival
  (roster, decks, coach upgrades); an unknown `rival_builder` raises
  `UnsupportedSave`.

## 8. Open decisions

1. **Shop count.** Recommendation: the literal rule, **N-1 shops** (shops
   before weeks 1..N-1), so week 1 is a fresh draft and you keep a one-shop
   head start. Alternative: N shops (parity), about 5 points harder (§6.3).
2. **Difficulty power offsets.** Recommendation: **Easy 0, Standard −1.5,
   Hard −2.5** (today −0.5 / 0 / +0.5), which hits about −5 points (§6.4).
   They stay named constants in `football_ai.py`. **Built:** each offset
   eases in from a week-1 value (Easy −1.0, Standard −0.5, Hard −1.0) to the
   tuned value by week 3, in one formula (`difficulty_power_offset`), so the
   difficulties stay in order in every week (§6.7): −3.7 / −6.1 / −6.7
   points.
3. **Bye Week.** Recommendation: rivals **never** buy it (no schedule to
   skip).
4. **Challenge.** Recommendation: rivals **never** buy it (the AI has no
   challenge moment); a later step could add AI challenges if wanted.
5. **Remove One Card.** Recommendation: Standard and Hard may use it (once
   per visit, the real rule) on their weakest named card, but never a
   family's last card and never a bonus card; Easy never does.
6. **Next Day.** Recommendation: at most Easy 0, Standard 1, Hard 2 per visit,
   and only with at least 4 AP left.
7. **Bracket strength link.** Recommendation: **no**. AI-vs-AI games stay
   decided by the bracket RNG from seeds (no extra builds, the bracket RNG
   contract unchanged).
8. **AI bonus cards.** Recommendation: rivals play any non-Challenge bonus
   card first at an offensive decision with more than 10 seconds left, and the
   policy values bonus cards at **0.5** (rivals only), keeping snaps near 67.
9. **Catalogs.** Recommendation: rivals always use the default catalogs,
   never the controller's `shop_catalogs` override.
10. **Pretend games.** Recommendation: not played (speed; no use for the
    result).
11. **The rival doesn't know when it meets you.** Recommendation: its policy
    values everything against its own season (to week 13), so a rematch is a
    true continuation (§1.5).
12. **Save format.** Recommendation: **bump to 9** with `rival_builder: 1`
    (§7). Alternative: no bump, since nothing new is strictly needed.
13. **Hard is easier early than today** (weeks 1-3: you win 57% instead of
    31%). Recommendation: accept for now and judge in playtests (step 7). If
    it feels too soft, the simplest fix is a power offset that eases in over
    weeks 1-3 (for example Hard −1.0 in weeks 1-3, −2.5 after), not measured
    here. **Built:** the offsets ease in (#2), because flat offsets also put
    Easy above Standard in weeks 1-3. Weeks 1-3 now: you win 67.7% / 59.7% /
    46.0% against Easy / Standard / Hard (legacy 49.7% Standard, 34.0%
    Hard).
14. **Speed budget.** Recommendation: 100 ms for a week-13 rival on this Mac,
    with lazy re-scoring (§1.7). Building the rival in the background
    during the shop is a fallback only if a slower machine needs it.
15. **Transfers hook.** Recommendation: retire `generate_opponent_roster(transfers=)`
    and `FootballTransferPick`; AI Transfers come from the shop.
16. **Easy never opens coach slots**, so Easy rivals never own coach
    upgrades. Recommendation: accept (it is part of "shops loosely").
    Alternative: let Easy open the first slot at random.
17. **Stat sense by difficulty.** Recommendation: Easy and Standard value
    stamina and volatility by the draft's overall score (what the cards
    suggest); Hard by their real effect (power matters most). This is a large
    part of why Hard is the best shopper.
18. **The measurement standard.** Recommendation: the season-long human
    proxy (§6.1) becomes the harness's `--season` mode and the reference for
    later difficulty tuning (step 7).

## 9. Build plan

Ordered for the implementation prompt; each step ships with its tests.
Commit nothing until reviewed.

1. **Shop owner prefix** (`football_shop.py`): `deck_owner=` for starter and
   purchased copy ids; public `unlock_availability` and unlock cost lookup.
   Tests: default ids unchanged (`human:`), AI ids prefixed, saved shops
   restore with either prefix.
2. **Draft on a given stream** (`football_ai.py`): `generate_opponent_roster(rng=,
   ...)` without offsets; retire `transfers=` and `FootballTransferPick`
   (and their tests); a test that the same stream gives the same draft.
3. **Rival builder and policy** (new `football_ai_shop.py`): `stable_seed`,
   streams (§1.3), the §1.2 loop, the §2 value model and the three
   difficulty policies, the §1.6 exceptions. Tests: determinism (same inputs
   → identical roster, decks, coach upgrades, purchase list), prefix
   consistency (the week-5 history is the start of the week-12 history),
   streams independent of the human's shop and match RNGs, every shop rule
   respected (no Bye Week, no Challenge, one Transfer per position, coach
   upgrades unique, 4-card minimum, Remove One Card once per visit, +AP cap),
   Easy wastes AP and Hard does not, and a speed test (week-13 build under the
   §1.7 budget on CI hardware, generous margin).
4. **Controller** (`football_controller.py`): `_start_match` uses
   `build_rival`; `team_b_coach_upgrades`; retire `PLAYOFF_EXTRA_CARDS_PER_ROUND`
   and the old deck call; set the §8 #2 power offsets. Tests: regular-season and playoff rivals, a
   rematch keeps its draft, the bracket RNG and other streams are untouched.
5. **Team B coach upgrades** (simulator): no code expected; tests that each
   upgrade kind changes Team B's play, kicks, returns and clock like Team A's.
6. **AI bonus cards** (`football_simulator.py`, `football_ai.py`,
   controller): Team B decks may hold bonus cards (`_initialize_decks`, not
   Challenge); side-aware `resolve_bonus_card` (not Challenge),
   `choose_bonus_card`, bonus cards skipped in play and conversion choice.
   Tests: each card for Team B (draws, extra draw, discard from Team A's
   defensive hand, 10-second clock, event record), the AI never plays
   Challenge, an all-bonus hand falls back to the basic run.
7. **Secret defense** (`tests/`): the §5.2 tests (Option Fit Clinic blind
   estimate, end-to-end hidden text with a fully shopped rival).
8. **Saves** (`src/persistence/migrations.py`, controller): version 9,
   `_migrate_8_to_9`, `rival_builder`, and the §7.2 tests.
9. **Measurement** (`scripts/measure_football_balance.py`): a `--season`
   mode with the Standard-shopping human proxy (§6.1) against `--rivals
   legacy|shopping`, reporting win rates by week bucket, points, yards per
   snap, rival Transfers and coach upgrades by week, and the week-13 build
   time; re-measure §6 on the built game.
10. **Docs:** AGENTS.md (a rival-shopping bullet: shopping history, streams,
    difficulty policies and exceptions, AI bonus cards; change "coach
    upgrades affect only the human team's match snapshot" to "each team's
    owned coach upgrades affect that team's match snapshot"; remove the
    "one extra deck card per round" playoff boost, keep +0.25 power; the
    Transfers bullet's "AI rosters get none yet" line), SYSTEM_MAP.md (the
    new module, controller entry point, tests, measurement mode),
    FUTURE_WORK.md (tick step 6, remove the Transfer follow-up's AI note,
    record the tuning dials for step 7), and this file's status.
