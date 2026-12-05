# Hand Cards and Stronger Energy: Proposal

Status: **approved and built** (2026-12-05; uncommitted, waiting for your
playtest). Decisions are in §4; the build's own choices are in §5. The card mockups are drawn with the game's own fonts and colors at the
real card size (`docs/mockups/`); the energy numbers come from a throwaway
script that patched the engine in memory and played seeded seasons like
`scripts/measure_football_balance.py --season` (scratchpad only, deleted with
the session). Builds on strategy step 4 (tired players), which is built but
uncommitted.

## 0. Summary

- **New cards everywhere.** The "OL+WR" picture goes from every screen. The
  two players become the middle of the card: each position big and centred,
  with a wide 4-segment energy bar under it in a match. A larger RUN / PASS /
  DEFENSE / BONUS band on top, the name (and the family only when the name
  doesn't say it), and yards and clock in equal cells at the bottom.
- **Energy in four bars that really matter.** Each play a player is in costs
  one bar; sitting out a play gives back half a bar; every drive and every half
  starts fresh. For a 50-stamina player, 3 bars = 75% power, 2 bars = 50%, the
  last bar = 25%. Higher stamina loses less per bar, lower stamina more.
- **Measured:** a tired player is on about 23% of played cards (under 1%
  today). How fast *defenders* tire decides scoring: at half a bar per play
  scoring stays near today; at a quarter bar offenses wilt (§2.4).

## 1. The new cards

**Revision 2 (2026-12-05), from your review:** the position picture goes
everywhere (hand, shop, Playbook, piles, popups); no percentages under the
bars; the position is centred and bigger with a wider bar under it; a larger
RUN / PASS band; no "~" on yards, and yards and clock the same size.

### 1.1 Mockups (game fonts and colors, real card size)

- `docs/mockups/cards-hand.png`: the match hand at real size (1280×720 game
  pixels); `cards-hand-zoom.png`: the same, 3×.
- `docs/mockups/cards-shop-and-piles-zoom.png`: shop / Playbook cards (no
  energy outside a match) and the deck / discard pile top card.
- `docs/mockups/cards-narrow-zoom.png`: the narrowest hand card (72 px), with a
  tired player and a perk star.

### 1.2 What was wrong

At about 96 × 210 game pixels (seven slots share the hand), today's card
stacks six things: a code picture whose bottom line the energy strip covers, a
two-line name, the family repeated under it ("PLAY-ACTION PASS / PLAY-ACTION
PASS"), a tag line competing with perk notes, a stats box, and tiny bars that
only make sense next to the picture's letters.

### 1.3 Hand card, top to bottom (96 × 205 game pixels)

Every region has a fixed position, so the player rows and stats line up
across the whole hand.

| Area | Size | Content |
|---|---|---|
| Band | 22 px tall, 14 px bold text (was a 3 px stripe; your request) | **RUN** (red) or **PASS** (blue); defense calls say **DEFENSE** in the color of the family they stop; bonus cards **BONUS** on gold |
| Name | up to 2 lines, 14 → 11 px (narrow cards 12 → 8) | the card name, never split mid-word |
| Family line | 10 px, muted | only when the name doesn't name the family ("POWER TOSS" → "TOSS RUN"); basic cards skip it |
| Player rows | 2 rows × 38 px | the position (18 px, centred), and under it a **4-segment energy bar across the row** (8 px tall, about 70 px wide; today's bar is 5 × 22 px); no percentages; a player down to 1½ bars or fewer gets an orange row and outline |
| Perk star | 9 px | a gold star in the top-left corner of the row whose perk is ready or would fire; the text is in the tooltip |
| Stats | 40 px | two equal cells, same size (17 px; narrow 15 px): **4.4** over EST YDS, **28s** over CLOCK; no "~" (your request) |

- **Defense calls:** band, name, the two defender rows with your defenders'
  energy, and STOPS + the family (in its color) at the bottom. The active call
  keeps today's ACTIVE slot.
- **Bonus cards:** gold band and frame, name, the effect in the middle box, and
  "10s / CLOCK" (or NO TIME for Challenge) at the bottom.
- **Basic fallback:** the normal face with a FALLBACK band.
- **Narrow cards** (large hands, down to 72 px): the same layout with smaller
  name sizes and a 15 px stats font; nothing moves to the tooltip.
- **Disabled / not your turn:** the same veil as today.
- Removed: the code picture, the "QB TIRED" tag line (the orange row says it),
  the perk-note line, and the power percentages.

### 1.4 Everywhere else (the picture goes everywhere)

| Place | Today | New |
|---|---|---|
| Shop play / defense offers (`football_shop_view.py`, `draw_play_card_face`) | picture, name, family, "~6.8 EST YDS / 24s CLOCK" | the same band, name and family line; two position rows (20 px, no bar: there is no energy outside a match); "6.8 EST YDS / 24s CLOCK" in equal cells; the price button under it as today |
| Playbook review (`football_review_view.py`) | same face as the shop | same as the shop |
| Shop and Playbook inspect panels | picture at the top | the band and the two positions instead of the picture |
| Deck / discard pile top card (`football_match_piles.py`) | picture, name | small band, the positions "QB · OL" in 16 px, name |
| Pile list popup (`football_match_popups.py`) | picture per card | band and positions per card |
| Perk popup card preview (`football_match_perks.py`) | picture | band and positions |
| Bonus cards (shop, hand, piles) | their own text pictures ("OFF DRAW") | gold BONUS band and the name; the pictures go too (decision 1) |
| Challenge button on the outcome strip | the Challenge picture | a plain gold button with the CHALLENGE label (decision 1) |

The 12 position pictures and 6 bonus pictures under
`src/ui/assets/football_cards/`, `football_card_art.py`'s picture lookups, and
`scripts/process_football_card_art.py` are retired with it (decision 2).

### 1.5 Scope

| Area | Change |
|---|---|
| `src/ui/football_card_faces.py` | one shared card face (band, name, family line, two position rows, stats cells) used by the hand, shop, Playbook, and inspect panels; an energy option for match cards |
| `src/ui/football_match_hand.py` | `_draw_card` uses the shared face; the tag and perk-note lines go; the perk star; tooltip carries perk notes |
| `src/ui/football_match_energy.py` | 4-segment bars with half segments, sized to the row |
| `src/ui/football_ui_kit.py` | `draw_card_shell` gets the 22 px band and no art tile |
| Piles, pile popup, perk popup, outcome-strip Challenge button | mini faces and a text button |
| `src/ui/football_card_art.py`, `assets/football_cards/`, `scripts/process_football_card_art.py` | removed (or kept unused, decision 2) |
| Tests | text fit for every face at 3-12 card hands and every shop / Playbook size; the mid-word rule; the perk star; secret-defense checks unchanged; `test_football_card_art.py` retired |

No engine or save change. The window sizes the game supports stay the same;
on a phone-sized window every text above is at least 8 px and the band 12-14 px
(game pixels, before the app scales up).

## 2. Stronger energy

### 2.1 Rules (your request, with the open details filled in)

| Rule | Today (step 4) | Proposal |
|---|---|---|
| Scale | 0-100% | **4 bars**, in half-bar steps, never below the last bar |
| A play you're in (offense) | −2 to −10 points by stamina | **−1 bar** |
| The call's two defenders, each rival play | half the offense cost (basic calls a quarter) | **−½ bar** (basic calls **−¼ bar**) (decision 3) |
| Sitting out a play | +5 points | **+½ bar** |
| New drive | +20 points | **back to full** |
| Halftime, overtime | full | full |
| Power | −30% at 0% energy | **power kept = 1 − bars lost × 0.5 × (1 − stamina)**, at least 10% |
| Stamina's job | how fast you tire | **how much each lost bar costs** |

Power kept by bars (effective stamina, upgrades included):

| Stamina | 4 bars | 3 bars | 2 bars | 1 bar |
|---|---|---|---|---|
| 45% (Basic) | 100% | 72.5% | 45% | 17.5% |
| **50%** | **100%** | **75%** | **50%** | **25%** |
| 55% | 100% | 77.5% | 55% | 32.5% |
| 60% | 100% | 80% | 60% | 40% |
| 80% | 100% | 90% | 80% | 70% |
| 100% | 100% | 100% | 100% | 100% |

Example, 50-stamina QB: plays snap 1 at 100%; called again on snap 2 at 75%;
sits snap 3 (+½), so snap 4 at 87.5%. Calling the same pair three times running
plays the third at 50%.

### 2.2 What stays

Energy is still rebuilt from match events (no save change); kicks, two-point
tries, bonus cards, and overturned snaps still cost nothing; the blind
estimate still treats the rival's defenders as rested; you still never see the
rival's energy; "THEIR RB TIRED" still names a rival offensive player at 1½ bars or fewer.
Labels become the bar count (FRESH at 4, then 3 / 2 / 1 bars); "TIRED" means
1½ bars or fewer (the orange row).

### 2.3 AI

Standard's nudge becomes 0.35 × (−3 × bars lost) for the card's most tired
player (the old formula was tuned for small drops); Hard sees energy in its
estimate as now; Easy and every defense have no fatigue logic. The AI shop's
stamina value (Hard) is re-derived from the new table (each point of stamina
now protects power directly).

### 2.4 Measured (Standard-AI proxy, 40 seasons per difficulty, 520 games each)

| Model | Wins vs Easy / Standard / Hard | Proxy yards/snap vs Standard | Proxy scoring drives vs Standard | Rival scoring drives vs Standard | Played cards with a player under 2 bars / under 50% (proxy; rival) |
|---|---|---|---|---|---|
| Today (step 4) | 82.5 / 65.4 / 61.0% | 6.88 | 51.5% | 39.7% | 0.7%; 0.3% |
| Proposal, defenders −½ bar | 85.8 / 69.2 / 64.6% | 6.91 | 51.2% | 36.9% | 24%; 23% |
| Defenders −¼ bar | 85.8 / 74.2 / 64.2% | 5.71 | 37.0% | 23.0% | 23%; 19% |

- Your rules make tiredness common and decisive: about one played card in
  four has a player under two bars (1 or 1½ bars).
- **The defenders' drain is the big dial.** At −¼ bar the offense tires four
  times faster than the defense, so every offense wilts and scoring collapses
  for both teams. At −½ bar scoring stays near today's. *Recommended: −½ bar*
  (decision 3).
- Both versions make the proxy win 3-9 points more: the rivals handle a hard
  fatigue rule worse than the proxy, which plays the same Standard AI but
  shops for stamina. This belongs to the difficulty retune (strategy step 6);
  the AI nudge in §2.3 was not prototyped.

### 2.5 Scope

| Area | Change |
|---|---|
| `src/engine/football_fatigue.py` | bar costs, half-bar rest, drive reset, floor; power-kept formula by stamina; labels by bars |
| `src/engine/football_simulator.py` | `_adjusted_player_power` takes the player's effective stamina |
| `src/engine/football_ai.py`, `football_ai_shop.py` | Standard nudge; Hard stamina value |
| UI | 4-segment bars (with the card redesign), tooltip "QB 2 bars: 50% power", Depth Chart bars |
| Docs, tests | AGENTS.md tired-players bullet, the step-4 tests rewritten to bars, a new measurement |

No save change: energy is rebuilt from events.

## 3. Build order

1. Energy rules (§2), with today's cards showing 4 segments; playtest.
2. The new card face in the hand, then the shop, Playbook, piles, and popups
   (§1); playtest.

## 4. Decisions (approved 2026-12-05)

From the review: the picture goes everywhere; no percentages; position centred
with the bar under it; larger band; no "~"; equal-size yards and clock; names
at the biggest size that fits, up to 3 lines (the family line gives way).

1. Bonus card pictures and the Challenge picture are replaced by the gold BONUS
   band and a gold text button.
2. The 19 picture files, `football_card_art.py`, its test, and
   `scripts/process_football_card_art.py` are deleted.
3. Stamina sets the power lost per bar.
4. Defenders lose ½ bar per rival play (¼ on the six basic calls).
5. Nobody drops below the last bar.
6. Perks show as a gold star on the player's row; the text is in the tooltip.
7. The tooltip keeps a power line ("QB 2 bars: 50% power"); the Depth Chart
   shows the 4-segment bar and a FRESH / TIRED label.

## 5. Choices made during the build

- **Long names:** names break at spaces and at the name's own hyphens
  ("MAX-" / "PROTECT"), never inside a word; a single word too wide for the
  card (QUARTERBACK on a 72 px card) may be squeezed sideways to 75% so it can
  stay bigger. The name uses the card's full inner width.
- **Defense band:** "DEFENSE CALL" (the project's wording rule), shortened to
  "DEFENSE" when it can't fit (narrow hand cards).
- **Narrow stats caption:** "EST YDS" shortens to "YDS" when the cell is too
  narrow.
- **Shop borders** keep the rarity color for every card, bonus cards included
  (the gold band marks a bonus card).
- **Bonus effect text** shrinks to fit the box's height on narrow cards.
- **Tooltip yards** keep their "~" ("~6.4 yds expected"); only the card's
  number dropped it.
- **Tests:** seeded-run tests needed new seeds and a scripted player that
  calls its freshest pair, because a player who always calls the first card
  now tires badly.
