# Shop Layout and Player Popup: Proposal

Status: **layout A approved and built** (2026-12-06; uncommitted, waiting for
your playtest), with your review's change: the position tiles are restyled
(§2.1). The decisions in §7 were built with the recommendations. Project plan step
11 in [FUTURE_WORK.md](../FUTURE_WORK.md). UI only: no engine, save, or balance
change. Phase 1a (the duplicate-offer fix, §6) is already built and uncommitted.

The mockups are drawn by a throwaway script (scratchpad only) that starts the
real desktop, drafts a team, and sets up a realistic week-5 shop: 3-1 record,
permanent +power on the QB and O-line, a Rare Transfer signed at CB, an owned
coach upgrade, a pending RB stamina boost bought this visit, the LB +1 power
card just bought, and a Very Rare WR Transfer on offer. Every card, header,
panel, and button is drawn by the shop view's own code at the real 1280×720
canvas. Only the layout rectangles, the new tiles, and the popup are new.

## 0. Summary

- **Layout A (recommended):** a full-width row under the title with a tall,
  narrow DEPTH CHART button and the eight position tiles (offense, gap,
  defense). The offer boxes lose 82 px of height (about 15%) and keep their width.
- **Layout B:** DEPTH CHART on top of a column of eight tiles down the left
  edge. The boxes keep their height but lose 80 px of width, which squeezes the
  player-upgrade cards.
- **Layout C:** the strip runs along the bottom above the action bar, split
  OFFENSE | DEPTH CHART | DEFENSE. It costs the same height as A and keeps the
  top of the screen as it is today.
- **Player popup:** one player at a time, bigger than a Depth Chart card, with
  prev/next arrows. It shows the sprite, perk, stats, upgrades, coach bonus, and
  partner.

## 1. Mockups

| File | What it shows |
|---|---|
| `docs/mockups/shop-current.png` | today's shop, same scene (for comparison) |
| `docs/mockups/shop-layout-a.png` | **Layout A** as built (restyled tiles), 1280×720; `shop-layout-a-960x540.png` at 960×540 |
| `docs/mockups/shop-layout-b.png` | Layout B, 1280×720 |
| `docs/mockups/shop-layout-c.png` | Layout C, 1280×720 |
| `docs/mockups/shop-layout-{a,b,c}-960x540.png` | each layout as the smallest tested window (960×540, 0.75 scale) shows it |
| `docs/mockups/shop-tiles-zoom.png` | the built strip at 2×: QB focused, RB gold "+1 NEXT" flash, WR hovered, LB green flash, CB in Transfer gear, S with a pending upgrade |
| `docs/mockups/player-popup.png` | the built popup on the QB (permanent upgrade, coach bonus, active partner) |
| `docs/mockups/player-popup-transfer.png` | the popup on the signed CB (TRANSFER ribbon, tier line, no upgrades) |

## 2. The position tile (all layouts)

| Part | Detail |
|---|---|
| Head | the player's helmet and shoulders cropped from their own sprite (the helmet ellipse in `player_art._HELMETS`), in team colors, with Transfer gear (visor, gold stripe and rim) when signed; 50 px box (B: 44) with a gold underline |
| Position | short code (QB RB WR OL DL LB CB S), 13 px muted, with the power icon after it |
| Power | `shop.coached_player_stats(shop.roster, position)[0]`, the Depth Chart's MODIFIED power (fresh: no energy loss), 28 px (B: 22) |
| Pending | the temporary-upgrade hourglass in the top-right corner when the player has a pending upgrade (the same icon the Depth Chart's pending chips use) |
| Flash | when a purchase changes the number, the tile turns green (green edge, tint, green number, a "+1" chip) for `POWER_FLASH_MS` (proposed 800 ms), then fades back. Every tile whose number changed flashes: one tile for a player upgrade or Transfer, four for an offense/defense coach power upgrade |
| Focus | the usual white focus ring; Enter/Space or a click opens the popup; no hover inspect panel (the popup replaces it) |

Offense (QB RB WR OL) and defense (DL LB CB S) are split by a wider gap.

### 2.1 Revision (your review, 2026-12-06)

The mockup's tiles (a boxed head, then "QB" with a power icon and the number)
looked clunky. As built: translucent grey glass (a grey fill at low alpha with
a soft gloss on the top half and a thin light edge) instead of the panel blue,
for the tiles and the DEPTH CHART button alike; the head stands on the tile's
bottom edge with no box, over a faint shadow; the position code (letter-spaced
small caps), the power (28 px), and a small letter-spaced POWER caption are
right-aligned beside it, with the power icon on the POWER line (your second review). The flash chip ("+1.2", or gold
"+1 NEXT") and the pending hourglass sit in the top-left corner. The other
mockups are unchanged.

## 3. The three layouts

Box sizes in game pixels (card = one offer card inside the box):

| Box | Today | A | B | C |
|---|---|---|---|---|
| Player Upgrades | 600 × 262 (cards 138 × 216) | 600 × 231 (cards 138 × 185) | 520 × 262 (cards 118 × 216) | 600 × 232 (cards 138 × 186) |
| Coach Upgrades | 600 × 282 (cards 286 × 236) | 600 × 231 (cards 286 × 185) | 520 × 282 (cards 246 × 236) | 600 × 232 (cards 286 × 186) |
| Plays & Schemes | 624 × 556 (cards 195 × 250) | 624 × 474 (cards 195 × 209) | 542 × 556 (cards 168 × 250) | 624 × 476 (cards 195 × 210) |
| Strip | none | 1240 × 76: button 112 wide, tiles 131 × 76 | 150 × 556: button 150 × 60, tiles 150 × 54 | 1240 × 76: button 128 wide (centre), tiles 130 × 76 |
| DEPTH CHART button | 150 × 42 in the footer | 112 × 76, two lines with a small roster icon | 150 × 60, one line | 128 × 76, two lines with icon |

All three keep the header (SHOP, team, week/day, the rival card, AP), the
footer (NEXT DAY, PLAYBOOK, the "unspent AP" hint, FINISH SHOP, PAUSE), the
slot unlock buttons, and the inspect panel (it places itself beside its card,
so it follows the cards). The Transfer YES/NO confirm and the rarity-unlock
popup are centred over everything and don't change. Card faces stay the shared
face (`football_card_faces.py`).

### Layout A: strip under the title (recommended)

- **Shorter boxes:** −31 px player, −51 px coach, −82 px plays & schemes
  (cards −41 px, about 16%).
- **What shrinks:** player-upgrade and Transfer art tiles go from 96 to 69 px
  tall and the stat cell from 40 to 32 (value 22 → 19 px). The coach portrait
  goes from 104 to 77 px, the coach name from 20 to 17 px at most, and the
  short-line cell from 56 to 40 px (one or two lines at 15 px or less). On play
  cards, the shared face drops the family line when the name needs the room
  (ZONE READ loses "OPTION", POWER RUN loses "INSIDE RUN"), as the card rule
  already allows. Bonus and defense faces are unchanged. Nothing is cut off.
- **At 960×540:** tiles are 98 × 57 on screen, the power number about 21 px
  and the code about 10 px; everything stays readable (see the 960×540 file).
- **Why it's the pick:** the strip sits right under the AP and week, so the
  first look at the shop shows your team. Its order matches the Depth Chart and
  the draft, and the boxes keep their full width. The cost is about 15% of the
  boxes' height.

### Layout B: column down the left edge

- **Shorter boxes:** no: the boxes keep today's height but lose 80 px of
  width (player cards 138 → 118 wide, play cards 195 → 168).
- **What shrinks:** the narrow player-upgrade cards suffer most: Transfer
  names shrink to 13 px and the LEAVES line is cut off ("LEAVES: BOUNDARY
  RO…"), and the "+20%" stamina value no longer fits its cell. Fixing that means
  smaller stat text or a third line. Play faces keep the family line. The
  tiles get a 22 px number and a 12 px code.
- **At 960×540:** the tile number is about 16 px and the code 9 px, the
  smallest of the three, and the 54 px tiles are close together.
- **Why not:** it doesn't make room at the top, as the brief asked. The
  column reads as a sidebar, not as part of the shop, and the most crowded
  cards get narrower.

### Layout C: strip above the action bar, split OFFENSE | DEPTH CHART | DEFENSE

- **Shorter boxes:** the same as A (−30 / −50 / −80 px).
- **What shrinks:** the same as A.
- **At 960×540:** the same as A.
- **Why it might be better:** the top of the screen stays exactly as today
  (title, rival, AP, and the room for the transition message banner). The
  team sits just above FINISH SHOP / START MATCH, so it's the last check before
  kickoff, and your eye moves from a player-upgrade card down to the tile it
  changes. The DEPTH CHART button in the middle splits offense from defense with
  no extra labels.
- **Why A still wins:** the strip at the bottom is easy to miss on the first
  look, and the green flash happens far from the AP badge, where your eye goes
  after a purchase.

## 4. The player popup (same in every layout)

- **Size and place:** 860 × 520, centred over a dimmed shop. That's about
  three times a Depth Chart card's area.
- **Title:** the position written out ("QUARTERBACK") and "1 OF 8 · OFFENSE".
  A close button sits top right.
- **Arrows:** a prev and a next button on the panel's left and right edges,
  each showing the neighbour's code (S ◀ and ▶ RB for the QB). They step
  through all 8 players and wrap around, and Left/Right do the same. The popup
  stays open, and keyboard focus stays on the arrow you used.
- **Closing:** Esc, the close button, or a click outside.
- **Left column:**
  - the big sprite (with Transfer gear and the TRANSFER ribbon when signed);
  - the player name, plus the tier line ("RARE TRANSFER") for a Transfer;
  - a stats box with DRAFTED → NOW for power, volatility, and stamina. Values
    and colors match the Depth Chart's MODIFIED view (`_comparison`: green
    better, red worse, neutral unchanged). NOW is the coached value, as on the
    tile.
- **Right column, in sections:**
  - **PERK:** name, the tags (WITH WR, 1/HALF), the card line, and the full
    rules (`perk_rules`).
  - **UPGRADES:** permanent and pending, each with its stat, its amount, and
    REST OF RUN or NEXT MATCH; the same rows as the Depth Chart card back
    (`player_back_rows`), including the "Run 54 -> 55 · coached 66" line.
  - **COACH BONUS:** the side's draft coach (portrait, name, "Offensive coach
    · +20% power for your QB" from `position_modifiers`), then each owned coach
    upgrade on that side that changes player stats ("Iron Lungs: …"), or "No
    offense coach upgrades change this player yet."
  - **PARTNER:** the partner position and its player type ("WR · BOUNDARY
    ROUTE") and an ACTIVE chip (or NOT IN YOUR DECK), then "+10% power when
    both are on a play. 1 of your 6 plays pair them (Deep Pass)." Defense says
    "defense calls" and "(stops Screen Pass)".
- **Overflow:** if the right column ever outgrows the panel (a long perk plus
  many upgrades), it scrolls like the Depth Chart card backs (wheel, Page
  Up/Down, a scroll bar and a MORE hint). Nothing is dropped.
- **Input:** the popup takes all input while open, like the Transfer confirm
  (`popup_open`).

## 5. Phase 2 plan (after you choose)

### Files

| File | Change |
|---|---|
| `src/ui/football_shop_view.py` | new layout geometry (strip, shorter boxes), DEPTH CHART moves out of the footer into the strip, the tile buttons, art that scales with card height in `_paint_player` / `_paint_transfer` / `_paint_coach`, power-change tracking for the flash, opening and closing the popup |
| `src/ui/football_shop_roster.py` (new) | `draw_position_tile`, the strip's geometry, `PositionTileButton`, the flash timing (`POWER_FLASH_MS`) |
| `src/ui/football_player_popup.py` (new) | popup state (position, scroll), drawing, input (arrows, Left/Right, Esc, click outside), and the partner count helper |
| `src/ui/player_art.py` | `draw_player_head` (the helmet crop, with Transfer gear) |
| `src/ui/football_depth_chart.py` | share `_comparison` / `player_back_rows` with the popup (public names), and the number format if decision 2 changes it |
| `src/ui/football_run_screen.py` | the shop's focus order and the popup's input routing (it blocks the shop like the other popups) |
| `tests/test_shop_player_strip.py` (new); `tests/test_football_shop_screens.py` | the tests below; existing shop tests updated for the moved DEPTH CHART button |
| `AGENTS.md`, `SYSTEM_MAP.md`, `FUTURE_WORK.md` | the new layout, popup, and step 11 marked done |

### Tests

- **Text fit:** every shop text (tiles, offers, footer, popup on each of the 8
  players, including a Transfer, a player with many upgrades, and the longest
  perk) stays inside its box (`text_audit`). Checked at 1280×720, 960×540, and
  1024×768 through the desktop's scaled window, and with the week-5 offers,
  every bonus/energy card, Remove One Card, and locked slots.
- **Power matches:** each tile's number equals the Depth Chart's MODIFIED power
  for the same state (`modified_player_stats`). It's still equal after a
  permanent upgrade, a Transfer, and a coach power upgrade.
- **Flash:** after a power purchase only the changed tiles flash, and they stop
  after `POWER_FLASH_MS` (fake clock). A coach power upgrade flashes four tiles.
  Next Day, a stamina-only buy, or a Playbook round trip flash nothing.
- **Popup:**
  - a click and Enter/Space on a tile open that player;
  - the arrows and Left/Right step through all 8 and wrap;
  - Esc, the close button, and a click outside close it, with focus back on
    the tile;
  - the shop takes no input while it's open;
  - the Transfer confirm and the unlock popup can't open on top of it.
- **Focus order:** Tab goes through DEPTH CHART, the 8 tiles (offense then
  defense), the offers, then the footer. That's the order for A; B and C get
  their own.
- **Popup content:** the coach line matches `position_modifiers`; the partner
  count matches the decks (ACTIVE vs NOT IN YOUR DECK); Transfer ribbon and
  tier only when signed; pending upgrades say NEXT MATCH.

## 6. Phase 1a (built): duplicate offers

- **Engine:** `FootballShop._mark_play_slot_purchased` now marks only the
  bought slot. Another Plays & Schemes slot showing the same card stays buyable
  at its own cost and gives its own copy.
- **Shop screen:** it buys the clicked slot by index (`purchase(section,
  slot_number - 1, …)`). Buying by card id still takes the first unbought match.
- **Unchanged:**
  - a card bought today still isn't rolled into a new slot until Next Day;
  - Remove One Card is still once per visit;
  - nothing new is saved (`play_slots_purchased` already holds indexes).
- **Rivals:** their simulated shopping already buys by slot index, so they can
  now buy both copies. Builds stay deterministic, though a rival that meets a
  duplicate offer may now spend differently than before.
- **Tests:**
  - `test_each_duplicate_play_slot_is_its_own_offer_until_next_day` and
    `test_two_identical_bonus_offers_can_both_be_bought_across_a_save`
    (`test_football_shop.py`);
  - `test_two_identical_offers_buy_the_clicked_slot_and_stay_separate`
    (`test_football_shop_screens.py`);
  - `test_rivals_can_buy_both_copies_of_a_duplicate_offer`
    (`test_ai_shopping.py`, Standard and Hard);
  - the old "every matching slot is spent" checks were updated.

## 7. Decisions for you

1. **Layout:** A (recommended), B, or C.
2. **Number format:** the Depth Chart shows coached power with every decimal
   (`63.8`, but a coach multiplier can give `66.99`). Recommendation: one
   decimal on the tiles, and the Depth Chart changes to match so the two always
   read the same.
3. **Pending temporary power:** the tile shows the Depth Chart number, which
   leaves out pending temporary upgrades, plus the hourglass. Recommendation:
   keep that, and have a temporary power buy flash the tile gold with a
   "+1 NEXT" chip while its number stays the same. The alternative is to show
   the next-match number on the tiles, which then differs from the Depth Chart.
4. **"Partner active":** ACTIVE when at least one owned play (or defense call)
   puts both players on the field, with the count. The alternative is to show
   only the partner, with no ACTIVE state.
5. **Flash length:** 800 ms (the hand's stamina refill flash is 600 ms).
6. **In-match Depth Chart:** leave it as it is (recommended), or later let its
   cards open the same popup (read-only, a follow-up).
