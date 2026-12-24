# Transfers: Proposal

> History: plan step 25 (2026-12-24) replaced these player types and perks. Current rules:
> [rules/perks.md](rules/perks.md).

Status: **approved and implemented** (2026-11-28; save format 8). Every
recommendation was accepted except two: Transfers use the **draft spread**
instead of fixed stats, and they are **+10% / +20%** better than the best
drafted specialist instead of +15% / +25% (§10 records each decision). The
confirm popup asks "Are you sure you want to replace your QB - Mesh Reader?"
(§1.5). §2 and §8.1-8.3 come from a throwaway prototype that patched the
engine in memory (since deleted); §8.4 is the built game.

This is Project plan step 5 in [FUTURE_WORK.md](../FUTURE_WORK.md). The format
follows [player-perks-proposal.md](player-perks-proposal.md) and
[play-rebalance-proposal.md](play-rebalance-proposal.md).

## 0. Summary

**What a Transfer is, in plain words.**

- **A new kind of player-upgrade card.** From the shop before week 4 onward
  (playoff shops too), a player-upgrade slot can sometimes offer a
  **Transfer**: a better player at one position who joins your team for the
  rest of the run. Buying it replaces the player at that position right away.
- **Two tiers.**
  - **Rare Transfer (4 AP):** one of that position's six normal specialist
    types (picked at random), with the same perk and partner as when drafted,
    but about **10% better stats** than the best drafted specialist at that
    position.
  - **Very Rare Transfer (6 AP):** a transfer-only player type with about
    **20% better stats** and one of **eight new big-moment perks** (one per
    position), each used once per game or once per half: erase a turnover,
    turn a good run into a breakaway, catch a 3rd-down miss for a first down,
    push a short-yardage play over the line, blow up a 3rd-down run, stop the
    rival's first 3rd down of the game, return your first interception for a
    touchdown, or chase down a breakaway.
  - Like a draft prospect, each offer rolls a small spread around those stats
    (±2 power, ±1 point volatility, ±3 points stamina); the card shows the
    rolled numbers and the player keeps them.
- **What you give up.** The old player leaves with every upgrade you bought
  for that player (permanent ones and any temporary ones still waiting for
  the next game). The card lists exactly what you lose, and a YES/NO popup
  asks "Are you sure you want to replace your QB - Mesh Reader?" (§1.5).
- **One per position.** Each position can take one Transfer per run; after
  that, Transfers for that position stop appearing.
- **The look.** A Transfer uses the position's normal pixel player with a
  dark visor, a gold helmet stripe and trim, and a small TRANSFER ribbon, all
  drawn in code, everywhere the player appears.
- **How strong.** One Rare Transfer adds about 0.7 expected yards to every
  call that position plays in (about +11%); a Very Rare one about 1.5 yards
  (about +23%), plus its perk. In whole games, three Rare Transfers lift a
  Standard team from 51% to 65% wins against Standard (26% to 48% against
  Hard); one Rare Transfer is worth about one to two of today's best stat
  upgrades (§8).
- **No new decisions in a match.** Every new perk fires by itself. Only the
  shop gets one new popup, so the 15-30 minute run goal is unaffected.
- **AI teams.** This step only defines what an AI Transfer looks like on a
  generated rival (§7). AI teams start getting them in Project plan step 6
  (AI shopping parity); no stopgap for AI teams in this step.

**What stays the same.** Draft offers, the 48 drafted specialists and their
perks, every stat upgrade, coach upgrades, and the secret-defense rules (none
of the eight new perks depends on the rival's call, §4.3). Old saves load
unchanged (save format 8, a no-op migration, §9).

**Correction to FUTURE_WORK.md.** Its earlier Transfers note said "+15% over
a starting player (power 50 -> 57.5)". The approved rule is +10% / +20% over
the **best drafted specialist** at the position (power about 53 -> 58 / 64).

**Decisions** are recorded in §10 and the build plan is in §11.

## 1. The Transfer card

**In short.** A Transfer looks like a small player card, not like the
icon-only stat upgrades: the player's portrait in Transfer gear, the type
name, the new stats beside the current ones, the perk line, and a red strip
saying who leaves and what goes with them.

### 1.1 Name and text

| Field | Rare | Very Rare |
|---|---|---|
| Card title | `RARE TRANSFER · QB` | `VERY RARE TRANSFER · QB` |
| Player name (second line) | the type's name, e.g. `Pocket Anchor` | the transfer-only type, e.g. `Gunslinger` |
| Shop card name (`FootballShopCard.name`) | `Rare QB Transfer: Pocket Anchor` | `Very Rare QB Transfer: Gunslinger` |
| Card id | `transfer_rare_<type_id>`, e.g. `transfer_rare_qb_oline_pocket_anchor` (48 ids) | `transfer_very_rare_<position>`, e.g. `transfer_very_rare_qb` (8 ids) |
| Description | `QB: Pocket Anchor joins for the rest of the run (59 Power, 6% Volatility, 55% Stamina; Pocket Presence). Your QB Mesh Reader leaves with every upgrade bought for that player. One Transfer per position. 4 AP.` | Same pattern, 6 AP, with the Very Rare perk name. |

The description is built from the card's data and the current roster at
display time; it never names a player that is not on the roster.

### 1.2 How it differs from a stat upgrade

| | Stat upgrade (today) | Transfer |
|---|---|---|
| Face | Stat icon + value + duration icon, no words | Portrait in Transfer gear, `TRANSFER` ribbon, type name, three stat rows, perk card line |
| Stats | One stat, one nominal change | All three, as rolled for this offer: `Power 55 → 59`, `Volatility 9% → 6%`, `Stamina 56% → 55%` (current player's run stats on the left) |
| Border and label | Rarity color (Common to Very Rare) | Rarity color (Rare blue, Very Rare its existing color) plus a gold inner trim |
| Bottom strip | none | Red `LEAVES: MESH READER +3` strip (or `LEAVES: BASIC QB` when there is nothing else to lose); once bought, a gold `SIGNED` line instead, with neutral stat colors |
| Price button | cost | cost; PURCHASED after buying, like other player cards |

Stat arrows compare against the player's **run** stats (permanent upgrades
included), because that is what is being replaced. A Transfer can show a
lower number in one stat than a heavily upgraded old player; the arrow is
then red. That is intended: the card tells the truth.

### 1.3 The inspect panel (hover or focus)

The shared inspect panel (`football_inspect.py`) gets a Transfer layout:

1. Title, player name, rarity, cost.
2. The three stats as "before -> after" against the current player (the card
   shows the rolled values colored green or red against the current player).
3. Partner: `PARTNER: WR` and whether that partner is on the roster (the
   draft's `partner_callout`).
4. The perk: name, WITH/limit tags, and the full rules
   (`perk_rules` from `football_player_perks.py`).
5. **You will lose** (only when there is something to lose):
   - the old player: type name and perk name (`Mesh Reader · Mesh Read`);
   - each permanent upgrade bought for that position this run, one line
     each, as the Depth Chart back lists them (`+3 Power, permanent`);
   - each temporary upgrade still pending for the next match
     (`+4 Power, next match only (pending)`).
   - A Basic player with no upgrades shows `Basic QB (no perk, no upgrades)`.

Once the Transfer is bought (its slot is PURCHASED, or the roster's player at
that position is already this Transfer), the panel says the player joined for
the rest of the run and shows their stats, partner, and perk, with no
"replacing" text, change list, or "you will lose" section.

### 1.4 The "you will lose" list, exactly

The list is the old player's type and perk, every entry for that position in
`run_purchased_upgrades` that is permanent, and every entry for that position
in `pending_player_upgrades`. Temporary upgrades from earlier, already played
weeks are not listed: they were spent. Coach upgrades, coach position
modifiers, and deck cards are never lost.

### 1.5 Confirm flow (approved)

Buying a Transfer is the only shop purchase that removes things and it can't
be undone, so it gets a YES/NO popup in the same panel and button style as
the kick menu's confirmation (`football_match_kick.py` / the ui-kit popup
panel). The question names the position and the current player's type, in
the form "Are you sure you want to replace your POSITION - PLAYER TYPE?":

```
Are you sure you want to replace your QB - Mesh Reader?
Pocket Anchor joins. Mesh Reader leaves with 3 upgrades.
This can't be undone.
            [ YES ]   [ NO ]
```

- Position names are the roster's display names: QB, RB, WR, O-Line,
  D-Line, Linebackers, Cornerbacks, Safeties (the same words as the Basic
  types' names, e.g. "replace your O-Line - Basic O-Line").
- The second line names the new player and counts the upgrades that leave
  (`leaves with no upgrades` when there are none; `1 upgrade` singular). The
  full list stays on the card's inspect panel (§1.3).
- YES buys it; NO, Esc, or a click outside closes the popup and spends
  nothing. The popup always appears (even for a Basic player with no
  upgrades), so the flow is the same every time.
- The popup is modal like the kick confirmation; when closed, nothing else
  in the shop is blocked.

## 2. Stats

**In short.** Each position has a Rare and a Very Rare **base**: the
position's best drafted specialist (by the draft's overall score) improved by
10% (Rare) or 20% (Very Rare) in every stat. Power and stamina go up by that
much, volatility goes down by that much; rounding is to whole numbers and
whole percents, ties toward the better value. Each offer then rolls the
draft's spread around that base (approved, §2.3).

### 2.1 The reference player and the numbers

"Best specialist" = highest overall score `power + 40 × stamina − 100 ×
volatility` among the position's six drafted types (the draft's
`prospect_score`; never shown to players). Average specialist = the mean of
the six types' base stats. Basic is 46 / 12% / 45% at every position.

| Position | Basic | Average specialist | Best specialist (reference) | **Rare Transfer base** | **Very Rare Transfer base** | Score: Basic / avg / best / Rare / VR |
|---|---|---|---|---|---|---|
| QB | 46 / 12% / 45% | 53.0 / 9.2% / 54.2% | Pocket Anchor 53 / 7% / 52% | **58 / 6% / 57%** | **64 / 6% / 62%** | 52.0 / 65.5 / 66.8 / 74.8 / 82.8 |
| RB | 46 / 12% / 45% | 54.0 / 11.0% / 52.7% | Pull-Guard Back 55 / 10% / 52% | **61 / 9% / 57%** | **66 / 8% / 62%** | 52.0 / 64.1 / 65.8 / 74.8 / 82.8 |
| WR | 46 / 12% / 45% | 54.0 / 10.2% / 53.5% | Release Specialist 53 / 9% / 57% | **58 / 8% / 63%** | **64 / 7% / 68%** | 52.0 / 65.2 / 66.8 / 75.2 / 84.2 |
| O-line | 46 / 12% / 45% | 53.7 / 9.7% / 54.7% | Drive Blocker 54 / 10% / 60% | **59 / 9% / 66%** | **65 / 8% / 72%** | 52.0 / 65.9 / 68.0 / 76.4 / 85.8 |
| D-line | 46 / 12% / 45% | 55.3 / 10.7% / 50.8% | Contain End 52 / 7% / 55% | **57 / 6% / 61%** | **62 / 6% / 66%** | 52.0 / 65.0 / 67.0 / 75.4 / 82.4 |
| Linebackers | 46 / 12% / 45% | 53.3 / 10.0% / 55.0% | Run-Fit Captain 54 / 9% / 54% | **59 / 8% / 59%** | **65 / 7% / 65%** | 52.0 / 65.3 / 66.6 / 74.6 / 84.0 |
| Cornerbacks | 46 / 12% / 45% | 53.7 / 9.5% / 52.8% | Edge Corner 52 / 8% / 56% | **57 / 7% / 62%** | **62 / 6% / 67%** | 52.0 / 65.3 / 66.4 / 74.8 / 82.8 |
| Safeties | 46 / 12% / 45% | 54.2 / 10.2% / 52.8% | Range Safety 53 / 8% / 54% | **58 / 7% / 59%** | **64 / 6% / 65%** | 52.0 / 65.1 / 66.6 / 74.6 / 84.0 |

Format: power / volatility / stamina.

**With the spread** (each offer rolls ±2 power, ±1 point volatility, ±3
points stamina around its base, §2.3), the score ranges are:

| Position | Best possible drafted roll | Rare roll (worst – best) | Very Rare roll (worst – best) |
|---|---|---|---|
| QB | 71.0 | 70.6 – 79.0 | 78.6 – 87.0 |
| RB | 70.0 | 70.6 – 79.0 | 78.6 – 87.0 |
| WR | 71.0 | 71.0 – 79.4 | 80.0 – 88.4 |
| O-line | 72.2 | 72.2 – 80.6 | 81.6 – 90.0 |
| D-line | 71.2 | 71.2 – 79.6 | 78.2 – 86.6 |
| Linebackers | 70.8 | 70.4 – 78.8 | 79.8 – 88.2 |
| Cornerbacks | 70.6 | 70.6 – 79.0 | 78.6 – 87.0 |
| Safeties | 70.8 | 70.4 – 78.8 | 79.8 – 88.2 |

So every Very Rare roll beats every Rare **base**, every Rare roll beats the
best specialist's **base**, and the worst Rare roll roughly ties the luckiest
possible drafted prospect (at most 0.4 below it, at QB, Linebackers, and
Safeties). That tie needs both a perfect draft roll and the worst Transfer
roll, and is accepted. The import-time check (§11) enforces exactly these
three facts.

For comparison with the older FUTURE_WORK note ("+15% over a starting
player", 50 / 10% / 50%): that would be 58 / 9% / 58% (Rare), almost the
same power as this table's Rare base.

Note on the high-power specialists: types like Gap Runner (59 power) or
Vertical Architect (58) already have Rare-level power; their Transfer
mostly adds stamina and steadiness. That is a consequence of measuring
against the best **overall** specialist rather than the best power.

### 2.2 Expected yards for the families each position plays in

Measured at the **base** stats with `calculate_play_estimate`: every other
player is an average specialist, no coach and no partner bonus, the call
does **not** stop the play, averaged over the family's named cards, the five
other defense-call families, and fatigue at 0 / 15 / 30 prior snaps. Offense
rows: the offense's expected yards per call (higher is better). Defense
rows: the rival offense's expected yards per call against a call that
position plays in (lower is better). The last column is the chance to
convert 3rd-and-5 on that call (it shows the volatility effect: steadier
players convert more). A ±2 power roll moves a row by about ±0.3 yards.

| Position | Family / call | Basic | Avg | Best | **Rare** | **Very Rare** | 3rd-and-5: avg → Rare → VR |
|---|---|---|---|---|---|---|---|
| QB | Toss Run | 5.67 | 6.65 | 6.64 | **7.35** | **8.19** | 64% → 75% → 86% |
| QB | Option | 5.82 | 6.80 | 6.79 | **7.49** | **8.34** | 63% → 72% → 82% |
| QB | Deep Pass | 7.47 | 8.10 | 8.09 | **8.54** | **9.09** | 52% → 53% → 53% |
| RB | Toss Run | 5.54 | 6.65 | 6.79 | **7.63** | **8.34** | 64% → 78% → 87% |
| RB | Inside Run | 4.98 | 6.15 | 6.29 | **7.16** | **7.90** | 67% → 86% → 93% |
| RB | Screen Pass | 4.97 | 6.06 | 6.20 | **7.03** | **7.74** | 56% → 67% → 76% |
| WR | Screen Pass | 4.97 | 6.06 | 5.94 | **6.64** | **7.48** | 56% → 63% → 73% |
| WR | Play-Action | 5.51 | 6.40 | 6.30 | **6.86** | **7.55** | 58% → 64% → 68% |
| WR | Deep Pass | 7.39 | 8.10 | 8.02 | **8.47** | **9.02** | 52% → 53% → 53% |
| O-line | Option | 5.73 | 6.80 | 6.87 | **7.57** | **8.42** | 63% → 73% → 83% |
| O-line | Inside Run | 5.02 | 6.15 | 6.22 | **6.96** | **7.85** | 67% → 82% → 93% |
| O-line | Play-Action | 5.54 | 6.40 | 6.45 | **7.02** | **7.71** | 58% → 65% → 68% |
| D-line | Option call | 7.69 | 6.53 | 6.92 | **6.29** | **5.67** | 58% → 55% → 47% |
| D-line | Inside Run call | 7.90 | 6.75 | 7.14 | **6.52** | **5.90** | 58% → 56% → 49% |
| D-line | Screen call | 7.90 | 6.74 | 7.13 | **6.50** | **5.87** | 60% → 57% → 49% |
| Linebackers | Toss Run call | 7.77 | 6.84 | 6.76 | **6.14** | **5.39** | 61% → 53% → 43% |
| Linebackers | Inside Run call | 7.67 | 6.75 | 6.68 | **6.06** | **5.32** | 58% → 51% → 42% |
| Linebackers | Play-Action call | 7.81 | 6.84 | 6.76 | **6.10** | **5.32** | 62% → 53% → 42% |
| Cornerbacks | Toss Run call | 7.80 | 6.84 | 7.03 | **6.40** | **5.78** | 61% → 56% → 48% |
| Cornerbacks | Screen call | 7.70 | 6.74 | 6.93 | **6.30** | **5.67** | 60% → 55% → 47% |
| Cornerbacks | Deep Pass call | 7.50 | 6.46 | 6.67 | **5.99** | **5.31** | 62% → 56% → 47% |
| Safeties | Option call | 7.56 | 6.53 | 6.67 | **6.04** | **5.30** | 58% → 52% → 42% |
| Safeties | Play-Action call | 7.91 | 6.84 | 6.98 | **6.33** | **5.54** | 62% → 55% → 45% |
| Safeties | Deep Pass call | 7.57 | 6.46 | 6.61 | **5.94** | **5.12** | 62% → 56% → 44% |

Reading the table: a Rare Transfer is worth about **+0.7 yards** per call it
plays in (offense) or **−0.6 yards** allowed (defense), and a Very Rare about
**+1.5 / −1.3**. For comparison, a Very Rare permanent Power upgrade (+4
power, 3 AP) is worth about +0.6 yards. Deep Pass moves least because its
gain is dominated by its breakaway roll and incompletion chance. "Best"
can read lower than "Avg" for some positions (D-line, WR) because the best
**overall** specialist there is a low-volatility type with less power; for
the same reason a D-line Rare Transfer is only a little better than an
average drafted D-line in yards allowed (it wins on steadiness and stamina).

### 2.3 The spread (approved)

Each Transfer offer rolls its stats when the offer is drawn, exactly like a
draft prospect (`roll_prospect`): power base ±2 whole points, volatility
base ±1 whole percentage point (never below 1%), stamina base ±3 whole
percentage points (never above 100%), uniform, from the **shop RNG**. The
card, inspect panel, and popup show the rolled numbers; buying the card
gives the player exactly those stats. Next Day rerolls the offer and so
draws new stats. The rolled stats are saved with the offer (§9), so a
restored shop shows the same numbers.

The rejected alternative, fixed stats, would have shown the same numbers on
every QB Transfer and needed no per-offer save data.

## 3. Rare Transfers

**In short.** All 48 drafted specialist types can arrive as Rare Transfers.
A Rare Transfer is exactly that type (same type id, perk, perk values,
partner position, and wording) with stats rolled around the §2 Rare base
instead of the type's own base stats.

### 3.1 Eligibility and how the type is picked

- **Eligible types:** all 48 specialists, 6 per position. Basic is never a
  Transfer. A type the roster already has at that position **is** eligible
  (it becomes "the same player, but better"), so every position always has
  six choices (decision 4).
- **Pick:** when a player-upgrade slot's rarity roll lands on Rare, the slot
  draws among the Rare **entries**: the 48 Rare stat-upgrade cards plus one
  entry per position that can still take a Transfer. If a Transfer entry is
  drawn, the slot then picks one of that position's six types with
  `rng.choice` on the **shop RNG** (the same RNG every shop roll uses), then
  rolls the offer's stats (§2.3) on the same RNG. The shown card is the
  `transfer_rare_<type_id>` catalog card, so a save stores the exact type on
  offer, and the rolled stats are saved beside it (§9). A Very Rare entry
  rolls its stats the same way.
- **Why entries, not 48 cards:** if each type were its own card in the Rare
  pool, half of all Rare slots would be Transfers. One entry per position
  keeps a Transfer as likely as any single stat card (§5.2 has the odds).

### 3.2 Perk and partner link

A Rare Transfer's perk and partner work exactly as when drafted, because the
engine reads both from the player's `player_type_id`:

- the perk is found through `team_perks` / `_roster_perks`
  (`football_perk_context.py`), so it fires with the same triggers, limits,
  charges, callouts, preview notes, ready/used badges, and the same
  secret-defense handling (`scheme_keyed_defense`);
- the +10% partnership bonus comes from `player_contribution_modifier`
  (`football_player_catalog.py`), so it applies whenever the partner position
  plays in the same call, capped at 130% with the coach modifier as today;
- the draft's partner callout and tracker read the same type data.

The only differences from the drafted type are the stats and the `transfer`
flag (§6, §9), which drives the look.

## 4. The eight Very Rare perks

**In short.** One new transfer-only player type per position, each with one
big, automatic moment. None of them needs a new prompt, and none depends on
the rival's secret call, so every one shows its callout to both players.

All eight are built like today's perks: a `FootballPlayerPerkKind` value and
a `FootballPlayerPerk` (kind, name, limit, effect type, `partner_required`,
values) on a new `FootballPlayerType` in `football_player_catalog.py`;
wording only in `src/ui/football_player_perks.py`; uses rebuilt from match
events by `football_perk_context.py` (`history.used(kind, team, scope)`);
and a `FootballPerkActivation` recorded on every firing. None is
`partner_required` (decision 6): a big moment should not silently fail
because the partner wasn't on the play. The partner link gives the normal
+10% partnership bonus.

### 4.1 Table

Partner links cover all six play families once: Deep (QB+WR), Inside Run
(RB+O-line), Screen (WR+RB), Option (O-line+QB) on offense, and the calls
that stop Inside Run (D-line+LB), Toss Run (LB+CB), Deep Pass (CB+S), and
Play-Action (S+LB) on defense.

| # | Perk | Player type (`type_id`) | Position + partner (family) | Trigger | Effect | Limit | Card line (≤60) | Why it's fun |
|---|---|---|---|---|---|---|---|---|
| T1 | **Short Memory** | Gunslinger (`transfer_qb_gunslinger`) | QB + WR (Deep Pass) | A play your QB is in (Toss Run, Option, Deep Pass) would be an interception or a lost fumble. | The turnover is erased: the play is an incompletion (pass) or a no-gain run (run); you keep the ball and the down advances. | 1/game | `QB play turned over: erased, no gain, you keep it (1/game)` (58) | The groan-then-relief moment; lets you keep throwing deep. |
| T2 | **Second Gear** | Home-Run Hitter (`transfer_rb_home_run_hitter`) | RB + O-line (Inside Run) | Your clean Toss Run or Inside Run gains 8+ yards and didn't already break away. | It breaks away: the gain becomes the larger of the normal gain and a breakaway roll in that family's range (stops at the goal line). | 1/game | `RB run of 8+ yards breaks away (1/game)` (39) | A good run turns into a house call; you can feel it coming. |
| T3 | **Spectacular Grab** | Spotlight Receiver (`transfer_wr_spotlight_receiver`) | WR + RB (Screen Pass) | On 3rd or 4th down (not goal-to-go), a pass your WR is in (Screen, Play-Action, Deep) falls incomplete. | It's caught instead, and the play gains at least the line to gain: a first down. | 1/game | `3rd/4th-down WR incompletion: caught for a 1st down (1/game)` (60) | Saves the drive at the exact moment it was dying. |
| T4 | **Push the Pile** | Road Grader (`transfer_oline_road_grader`) | O-line + QB (Option) | On 3rd or 4th down with 4 yards or less to go, a play your O-line is in (Option, Inside Run, or a completed Play-Action) ends short of the line to gain without a turnover. | The ball is spotted at the line to gain: a first down, or a touchdown when it is goal-to-go. | 1/half | `3rd/4th & 4 or less: a short OL play still converts (1/half)` (60) | The short-yardage and goal-line push; makes "go for it" brave but sane. |
| T5 | **Wrecking Ball** | Havoc End (`transfer_dline_havoc_end`) | D-line + LB (Inside Run call) | The rival's first run (any run family) on 3rd or 4th down, with no fumble. | Tackle for loss: the gain becomes a loss of 1 to the family's largest loss (the existing loss roll). | 1/game | `Rival's 3rd/4th-down run: tackled for a loss (1/game)` (53) | A 3rd-and-short stuff that forces a punt or a turnover on downs. |
| T6 | **Film Study** | Film-Room Backer (`transfer_lb_film_room_backer`) | LB + CB (Toss Run call) | The rival's first 3rd-down snap of the game (not a two-point try). | That play counts as stopped by your call, whatever you called. Spent even if your call already stopped it. | 1/game | `Rival's first 3rd-down snap of the game is stopped` (50) | You "knew it was coming"; the rival sees it in the perk tray and has to pick the play that suffers least. |
| T7 | **House Call** | Pick-Six Corner (`transfer_cb_pick_six_corner`) | CB + S (Deep Pass call) | Your team's first interception of the game (not on a two-point try). | It's returned for a touchdown. | 1/game | `Your first interception of the game is a pick-six` (49) | The biggest swing in football, once a game at most. |
| T8 | **Angle Tackle** | Eraser Safety (`transfer_s_eraser_safety`) | S + LB (Play-Action call) | A rival play breaks away (its long gain survived every other cap). | The runner is caught after 10 yards: the gain becomes 10 (or less if the goal line is nearer than 10, see rules). | 1/half | `Rival breakaway: caught after 10 yards (1/half)` (47) | Turns a sure touchdown into a first down; the rival's big play becomes your stand. |

Kind names: `SHORT_MEMORY`, `SECOND_GEAR`, `SPECTACULAR_GRAB`,
`PUSH_THE_PILE`, `WRECKING_BALL`, `FILM_STUDY`, `HOUSE_CALL`, `ANGLE_TACKLE`
(values `short_memory`, ...). Effect types: T1, T3, T7 `TURNOVERS`; T2
`TURNOVERS` (big plays); T4, T5, T8 `YARDS`; T6 `STATS` (counter status).
Values (named, read by the simulator): T2 `yards=8`; T4 `distance=4`; T8
`yards=10`; the others have none. Perk names are unique on each side
(checked by `_validate_catalog`). "House Call" is used instead of
"Pick-Six" so the perk name differs from its type name, and to avoid
confusion with the Ball-Hawk coach perk.

Callouts (`activation_result`): T1 `TURNOVER ERASED`, T2 `BREAKAWAY`,
T3 `CAUGHT: FIRST DOWN`, T4 `PUSHED FOR THE LINE` (or `PUSHED IN: TD`),
T5 `TACKLE FOR LOSS`, T6 `STOPPED`, T7 `PICK-SIX`, T8 `CAUGHT AFTER 10`.
Preview notes (`activation_preview_note`): only T6 is an estimate perk; its
note is `Stopped Film Study` (like Force & Fold's `Stopped` note). The other
seven fire during resolution and, like Hold the Line or Pass Pro today, have
no preview note; the perk tray's ready/used badge shows whether they are
still available.

### 4.2 Where each fits in the resolution order

The order from AGENTS.md, with the new perks in **bold**:

1. **Estimate inputs:** perk power → fatigue → coach and partnership → counter
   status (Force & Fold creates a stop, Silent Count may cancel one, then
   **T6 Film Study** forces the stop last) → scheme multipliers → coach-upgrade
   power → yards → family multiplier → −5 to 25 cap → risk odds.
2. **Roll** (normal gain, catch or fumble).
3. **Completion reroll:** Contested Catch.
4. **Result swaps** (at most one per play), offense first: Pass Pro →
   **T1 Short Memory** (interception, or a lost fumble on a run) →
   **T3 Spectacular Grab** (incompletion to catch); then defense: Tip Drill →
   Stunt Sack.
5. **Big-play roll** (loss or breakaway), then **T2 Second Gear** (offense),
   then **T5 Wrecking Ball** (defense; wins over T2 on the same play).
6. **Yards:** Orbit Breakaway → Fall Forward (never on a T5 play) → defensive
   caps (Contain, Deep Lock) → **T8 Angle Tackle** (last cap; caps win).
7. **Spot**, offense first (each side at most once): Move the Sticks, Pylon
   Reach, **T3's line-to-gain spot**, **T4 Push the Pile**; then the defense
   has the last word: Hold the Line, Last Line.
8. **Turnover return:** **T7 House Call** replaces the interception return
   (Ball-Hawk's +10 yards is moot).
9. **Clock**, then **cards**: unchanged.

### 4.3 Secret defense

None of the eight is call-keyed, so none goes in `OFFENSE_SCHEME_KEYED_PERKS`
or `DEFENSE_SCHEME_KEYED_PERKS`, every callout and Play Log entry is shown to
both players, and blind estimates keep T6 (its preview note shows on the
human's cards when the AI holds it). Why each one reveals nothing about the
AI's call:

| Perk | Trigger reads | Why no leak |
|---|---|---|
| T1 Short Memory | the turnover result | The turnover is visible anyway. A stopped call raises turnover odds, but that is a correlation the human already sees today with Pass Pro. |
| T2 Second Gear | the gain and breakaway result | Visible results only (same class as Fall Forward and Mesh Read, not keyed today). |
| T3 Spectacular Grab | the incompletion, down, distance | Visible. |
| T4 Push the Pile | the run's gain, down, distance | Visible. |
| T5 Wrecking Ball | the rival's down and the play family (run) | Fires on the first qualifying run **whatever the call**; it never checks which defenders play. |
| T6 Film Study | the down only | It fires and spends on the rival's first 3rd-down snap of the game **even when the call already stopped the play**, so "fired" says nothing about the call and the result is "stopped" either way. On that snap Silent Count neither checks nor spends (see rules), so the human's Silent Count badge can't leak the call either. |
| T7 House Call | the interception | Visible. |
| T8 Angle Tackle | the breakaway that survived the caps | Runs after Contain and Deep Lock (call-keyed caps). If one of those already capped the play there is no breakaway left, T8 doesn't fire, and nothing visible changes; the human never learns why. |

Read Keys is unaffected. Hot Route's and Silent Count's hidden callouts
stay hidden.

### 4.4 Full rules

Shared rules for all eight (as for today's perks): two-point tries never
trigger them; "half" means period 1, period 2, or overtime (all overtime
periods together); per-half uses refresh at period 2 and at the first
overtime period; per-game uses never refresh; uses are spent on the event
that fires them, and a Challenge that reverses that play does **not** refund
the use; only the match RNG is drawn, and only when a perk's condition holds
(T2 draws one breakaway roll, T5 one loss roll); every firing records one
`FootballPerkActivation` whose `value` is the measured effect (yards changed,
or 0).

**T1 Short Memory (QB, 1/game).**
- Fires when a play the QB is in (Toss Run, Option, Deep Pass) would end in
  an interception, or (runs) a lost fumble.
- Passes: the interception becomes an incompletion (5 seconds, as every
  incompletion). Runs: the fumble becomes a no-gain run (0 yards, the card's
  clock), and there is no big-play roll on it.
- Pass Pro (O-line, interceptions only, 1/game) is checked first; Short
  Memory fires only if Pass Pro didn't, so a team with both saves the bigger
  perk for a later fumble.
- A defensive swap can't follow (one swap per play), so Tip Drill can't turn
  the erased play back into an interception. A Tip Drill or Stunt Sack swap
  that happens on a play where Short Memory didn't fire is unaffected (Short
  Memory checks only the rolled result).
- 4th down: the play is no longer a turnover, but the down still advances, so
  a 4th-down miss is a turnover on downs at the spot. Inside your own end
  zone a no-gain run is not a safety (0 yards).
- House Call (T7) never sees an erased interception.
- Overtime: works the same; it can keep a sudden-death drive alive.

**T2 Second Gear (RB, 1/game).**
- Fires when your Toss Run or Inside Run has no fumble, no tackle for loss,
  did not already break away, and its rolled gain is 8 or more yards.
- The gain becomes `max(gain, uniform(family breakaway range))` (Toss
  15-50, Inside 15-45), one match-RNG draw; it stops at the goal line like
  every breakaway and sets `breakaway` unless a later cap removes it.
- Wrecking Ball (T5) on the same play wins (it is defense, step 5).
- Contain and Deep Lock never apply to runs. Angle Tackle (T8) can cap it at
  10 yards: the defense wins. Last Line (S1) can still stop the touchdown at
  the 1.
- Not on Option (that is the QB + O-line run and its own big-play profile).
- Overtime: a breakaway touchdown ends the game once the conversion is
  resolved.

**T3 Spectacular Grab (WR, 1/game).**
- Fires on 3rd or 4th down, not goal-to-go, when a Screen, Play-Action, or
  Deep Pass (the WR's families) is rolled incomplete. Not on an interception
  (that is T1's job, and the QB's).
- The incompletion is swapped to a catch (the offense's one swap), the
  normal gain stands, the catch takes the normal big-play roll (it can still
  break away), and at the spot step the gain is raised to at least the line
  to gain. That is the offense's one spot change, so Move the Sticks and
  Pylon Reach don't also apply on that snap.
- The defense still has the last word: Hold the Line (L3) can spot it short
  (rare: both perks are limited), and Contain / Deep Lock can cap the yards
  but never below the line to gain on this play (the spot step comes after
  the caps).
- Uses the card's clock (not 5 seconds), as a completion.
- Goal-to-go is excluded so the perk never scores a touchdown by itself.

**T4 Push the Pile (O-line, 1/half).**
- Fires on 3rd or 4th down with 4 yards or less to go, on a play the O-line
  is in: an Option or Inside Run without a fumble, or a completed
  Play-Action Pass, whose final gain (after the caps) is short of the line
  to gain. A short gain, no gain, or an ordinary tackle for loss all
  qualify.
- Not on an incompletion, interception, fumble, Stunt Sack, or a Wrecking
  Ball (T5) tackle for loss: the defense's perk wins.
- The gain becomes exactly the line to gain: a first down, or a touchdown
  when it's goal-to-go (the line to gain is the goal line).
- It is the offense's one spot change; Move the Sticks (Screen only) and
  Pylon Reach (WR plays, so possible on Play-Action) don't also apply.
- The defense has the last word: Hold the Line can still stop it short
  (when the push lands exactly on the line, Hold the Line's "less than 2 past
  the line" test passes); Last Line needs 5+ yards to the goal and so never
  meets a goal-line push.
- Fourth down: turns a failed "go for it" into a conversion; the AI's
  existing fourth-down choices do not read perks, so it doesn't plan for it.
- The first version (runs only, 3 yards or less, gains of 0+) fired only
  0.03 times a game (§8); this wider trigger is the proposal.

**T5 Wrecking Ball (D-line, 1/game).**
- Fires on the rival's first run (Toss Run, Option, Inside Run) on 3rd or
  4th down that wasn't fumbled. Not on two-point tries.
- The gain becomes a tackle for loss: `min(gain, −uniform(1, family largest
  loss))` (Toss and Option up to 5, Inside up to 4), one match-RNG draw, and
  no breakaway. It is spent even if the run was already a loss.
- Keep Read (R2, a 3rd+ down Toss Run can't lose yards) wins: Wrecking Ball
  doesn't fire and isn't spent.
- Fall Forward (R6, an Inside Run's 1-yard floor) doesn't apply to a
  Wrecking Ball play. Push the Pile and Second Gear never apply after it
  (defense wins).
- 4th down: a turnover on downs at the new spot. At the offense's own goal
  line the loss can be a safety; in overtime that ends the game.

**T6 Film Study (Linebackers, 1/game).**
- Fires on the rival's first 3rd-down snap of the game (not a two-point
  try), whatever the call, family, or players.
- That snap is resolved as stopped by your call (counter status `True`,
  with every stop effect: the matched-scheme power multipliers, the family's
  stopped yards, turnovers, losses, and breakaway rate).
- It is applied last in the counter step: Force & Fold is irrelevant, and the
  offense's Silent Count does **not** check or spend on this snap (keeps the
  secret, §4.3).
- It is spent even when the call already stopped the play.
- Previews: it is an estimate perk, so on that snap the offense's blind
  estimate shows every card as stopped, with the note `Stopped Film Study`.
  The AI offense sees the same blind estimate and picks accordingly. That is
  a fair, visible tell, not a leak: both teams see it in the perk tray.
- Coach perks that check matching (Coverage, Pressure / Blitz, Run Stop)
  follow the forced stop like they follow Force & Fold today; their callouts
  stay hidden as today.

**T7 House Call (Cornerbacks, 1/game).**
- Fires on your team's first interception of the game that isn't a
  two-point try (Tip Drill interceptions included).
- The return reaches the end zone: a defensive touchdown, then the normal
  conversion for the defense and the normal kickoff afterwards, exactly as a
  Ball-Hawk return touchdown works today.
- An interception erased by Pass Pro or Short Memory never reaches it.
- Challenge: if the human challenges and reverses the play, the use stays
  spent.
- Overtime: the defensive touchdown ends the game once the conversion is
  resolved.

**T8 Angle Tackle (Safeties, 1/half).**
- Fires when a rival play still has its breakaway after Contain and Deep
  Lock (Second Gear and Orbit Breakaway gains included) and gains more than
  10 yards.
- The gain becomes 10 yards. If the goal line is 10 yards away or less, the
  gain becomes the distance to the goal line minus 1 (the ball is spotted at
  the 1), so it still stops the touchdown. The play's `breakaway` flag is
  cleared.
- Last Line (S1) then has nothing to stop. A 10-yard gain still converts any
  distance of 10 or less, so it often gives a first down: intended (it saves
  the touchdown, not the drive).
- Never on a two-point try (they take no big-play roll).

## 5. Shop rules

**In short.** Transfers are just more cards in the player-upgrade slots,
from the shop before week 4 through the championship shop. A typical run
that reaches the playoffs sees about two Transfer offers; about half of runs
see a Very Rare one.

### 5.1 When they're offered

- From the shop before **week 4** (`game_number >= 4`, the coach-upgrade
  gate) through the **championship shop** (week 13), playoff shops included.
- Never in the shops before weeks 1-3.
- A position that already holds a Transfer is never offered another, at
  either tier (§5.4).

### 5.2 Odds and slots

- Transfers use the existing player-upgrade slots (3, or 4 once slot 4 is
  unlocked) and the existing `RARITY_WEIGHTS` roll (Common 40, Uncommon 30,
  Rare 20, Very Rare 10).
- Inside a Rare (or Very Rare) roll the slot draws uniformly among
  **entries**: today's 48 stat cards of that rarity plus one Transfer entry
  per position that can still take one. A drawn Rare entry then picks the
  type (§3.1); a Very Rare entry is the position's one transfer-only type.

| Open positions | Rare Transfer per slot | Very Rare Transfer per slot | Any Transfer per 3-slot day |
|---|---|---|---|
| 8 | 0.2 × 8/56 = 2.9% | 0.1 × 8/56 = 1.4% | 12.3% |
| 4 | 0.2 × 4/52 = 1.5% | 0.1 × 4/52 = 0.8% | 6.7% |
| 0 | 0 | 0 | 0 |

Expected offers in a run (about 1.5 shop days per week, 3 slots): a run that
reaches the championship (10 shops from week 4) sees about **1.9 Transfer
offers** (1.3 Rare, 0.6 Very Rare); P(at least one) ≈ 85%, P(at least one Very
Rare) ≈ 47%. A run fired around week 8 sees about 1.0. A fourth unlocked
slot adds a third.

- **No duplicates in one offer:** at most one Transfer offer per position is
  visible at a time (Rare or Very Rare), and the same card never shows twice.
- **Next Day** (1 AP) rerolls every unlocked slot as today, so it can find or
  lose Transfers; it clears the same-day "purchased" mark like other player
  cards.
- **Same-day purchase exclusion:** a bought Transfer stays in its slot as
  PURCHASED until Next Day or the next visit (the existing
  `_player_offer_purchased` rule). After the purchase that position is
  ineligible, so rerolls and slot unlocks never offer it again.
- Other offers already showing for that position (stat upgrades) stay and,
  if bought, apply to the new player.

### 5.3 Buying

1. Click the price (or Enter on the focused card): the confirm popup opens.
2. YES: AP is spent, the roster slot is replaced (§6), the slot shows
   PURCHASED. NO / Esc / outside click: nothing happens.
3. Not affordable: the price is dimmed as for every card; the popup never
   opens.
4. Blocked while a card removal is pending (like every purchase).

### 5.4 The one-per-position rule

The rule reads the roster: a position whose player has the `transfer` flag
(§9) can't be offered or bought a Transfer. Because a Transfer can never be
replaced (no later Transfer and no draft), that flag is the per-position
record; no separate list is needed (decision 8). When all eight positions
hold Transfers, Transfer entries simply leave the pool and stat cards fill
the slots as before.

### 5.5 Other shop interactions

| Feature | Interaction |
|---|---|
| Bye Week (6 AP, ends the shop) | Independent. A Transfer bought earlier in that visit is kept; the player plays the next scheduled game. |
| Remove One Card | Independent (different section); its once-per-visit rule is unchanged. |
| +1 future-shop AP (×2) | Makes 6 AP Very Rare Transfers easier to afford in later shops; no special rule. |
| Coach position modifiers | Belong to the coach and the position slot, so they apply to the Transfer as to anyone in that slot. |
| Coach upgrades (power, volatility, stamina caps) | Apply after Transfer stats as for any player; stamina still caps at 1.0. |
| Temporary upgrades bought this visit for the old player | Lost with the old player (listed on the card); AP is not refunded. |
| Stat upgrades bought after the Transfer | Apply to the Transfer as normal. |

## 6. Swap rules and the look

**In short.** The position slot stays; the person in it changes. Everything
that belonged to the old player leaves; everything that belongs to the team
stays.

### 6.1 What is replaced

| Replaced | Detail |
|---|---|
| Player type | Rare: the offered specialist type id. Very Rare: `transfer_<pos>_<name>`. |
| Perk | The new type's perk; the old perk is gone (its badge leaves the perk tray). |
| Partner link | The new type's partner position. |
| Stats | The offer's rolled stats (the §2 base for that position and tier, ± the draft spread), exactly as shown on the card. |
| Name | The new type's name. |
| Transfer flag | `rare` or `very_rare` (drives the look and the one-per-position rule). |
| Upgrade history for that position | The position's entries are removed from `run_purchased_upgrades` and `pending_player_upgrades`. |

### 6.2 What stays

| Stays | Detail |
|---|---|
| The position slot | Still the QB slot, etc. |
| Coach and coach modifiers | Position-based, unchanged. |
| Partnership rules | Same formula and 130% cap; only the type's partner changes. |
| Coach upgrades, decks, AP, record | Unchanged. |
| Appearance | The position's saved pixel player (skin tone and jersey colors) is kept, with the Transfer gear added (decision 9). |
| Fatigue | Nothing to reset: fatigue is per match and Transfers happen between matches. |

### 6.3 The look (all drawn in code)

A Transfer is the position's normal sprite (`draw_draft_player`) plus:

- **Visor:** a dark, nearly opaque shade over the helmet's face opening.
- **Gold helmet stripe and trim:** the helmet's center stripe in gold and a
  gold rim about one and a half art pixels thick on the shell.
- **TRANSFER ribbon:** a small gold banner with the word TRANSFER in the art
  tile's bottom-left corner, just above the accent bar, so it never covers the
  helmet (drawn by the card, not in the sprite). Very Rare uses the Very Rare
  rarity color for the ribbon's edge, Rare the Rare blue.

The helmet region differs per sprite, so the overlay uses one small helmet
box per asset key (five position sprites plus the Heisman hover pose),
measured once from the existing masks, and caches the result like
`_tinted_player`. `draw_draft_player` gets an optional `transfer` argument
(`None`, `"rare"`, `"very_rare"`) that every caller passes from the roster
player.

Where it shows: the shop Transfer card and its inspect panel and confirm
popup; the shop Depth Chart's player cards (front: ribbon and gear; back:
`RARE TRANSFER` or `VERY RARE TRANSFER` above the upgrades); the in-match
Depth Chart popup; stat-upgrade cards for a position that already holds a
Transfer; and the perk tray's tooltip (`TRANSFER` tag, text only). The draft
screen never shows Transfers (they arrive after the draft), and the main menu
draws no players. The Depth Chart's STARTING stats show the Transfer as
signed: the controller records it as the slot's starting player.

### 6.4 How the run screens show the change

- The shop card switches to PURCHASED and the Depth Chart and the shop's
  roster projections update at once (they read the shop roster).
- The Depth Chart front shows the new name, stats, perk line, ribbon; its
  back lists the new player's (empty) upgrade list, partnership, and perk.
- The shop header's message spot shows `POCKET ANCHOR JOINS YOUR QB SLOT`
  for a few seconds (the existing transient banner).
- Match screens need no change beyond the art: the perk tray, callouts, and
  Play Log read the roster.

## 7. AI hook (for Project plan step 6)

**In short.** An AI Transfer is the same object as a human one, so step 6
only has to decide *when* a rival gets one. This step adds nothing to AI
rosters.

- **Shape:** `FootballTransferPick(position, tier, type_id)`: Rare → a
  specialist `type_id` at that position; Very Rare → that position's
  transfer-only type.
- **Hook:** `FootballAI.generate_opponent_roster(..., transfers=())` replaces
  each listed position's drafted player with
  `transfer_player(position, tier, type_id, rng)` (the §2 base rolled with
  the draft spread on the AI's own RNG, as `generate_opponent_roster` already
  rolls its drafted prospects, plus the `transfer` flag), then adds the
  difficulty offset and any playoff `power_bonus` as it does for drafted
  players. Deterministic: the picks are an input, so they come from whatever
  seeded source step 6 chooses (a shopping history or a persistent AI team).
- **Perks:** AI Transfers' perks fire with no AI code, because all eight
  Very Rare perks are automatic and Rare perks are today's perks (the AI's
  Green Dog/Read Keys logic already exists).
- **Display:** a rival Transfer shows the TRANSFER tag on its perk-tray
  entries; rival players have no sprites today.
- **Interim (decision 10): none.** AI rosters do not change in this step;
  step 6 will measure the whole AI shop together.

## 8. Balance

**In short.** At the approved +10% / +20%, one Rare Transfer adds about 0.6-2.8
points of scoring margin per game (about one to two of today's best stat
upgrades); three Rare Transfers lift a Standard team from 51% to 65% wins
against Standard and from 26% to 48% against Hard; three Very Rare Transfers
with their perks reach 87% and 66%. Every Very Rare perk fires 0.2-1.0 times
a game with the approved limits, in the rare "big moment" band. Snaps per
game and decisions per match are unchanged, so run length is unaffected.

### 8.1 Method

The prototype script (path at the top) plays seeded AI-vs-AI games through
`scripts/measure_football_balance.py`'s `_full_game` (Team A Standard, Team B
Standard unless marked Hard, decks for game 1, 400 games per row, the same
400 seeds in every row). It patches in memory only:

- **Rare Transfer:** Team A's drafted player at that position keeps its type
  (perk and partner) and gets the §2 Rare **base** stats (no spread; the
  spread averages out).
- **Very Rare Transfer:** the §2 Very Rare base stats, a partner link per
  §4.1, the drafted perk removed, and (in "with perks" rows) the new perk,
  implemented by patching `resolve_offensive_play` at the §4.2 steps with the
  approved limits and the wider Push the Pile. "Stats only" rows leave the
  new perk out, so the perk's own effect is "with perks" minus "stats only".
- **Comparison:** +4 power added to Team A's drafted player (+4 power is
  today's Very Rare permanent Power upgrade, 3 AP).

Noise: with 400 games a win rate is good to about ±5 points (95%) and a
scoring margin to about ±1.4 points. The "all 8" row is a ceiling check, not
a realistic run.

### 8.2 Whole games (approved +10% / +20%)

Margin = Team A points minus Team B points per game (baseline −0.2).

| Team A gets | Opponent | Win rate | Points A; B | Margin | Yards/snap A; B |
|---|---|---|---|---|---|
| nothing (baseline) | Standard | 0.510 | 16.08; 16.25 | −0.2 | 5.71; 5.72 |
| +4 power at QB (one Very Rare stat upgrade, 3 AP) | Standard | 0.540 | 16.95; 15.76 | +1.2 | 5.77; 5.73 |
| Rare Transfer at QB | Standard | 0.535 | 16.82; 16.20 | +0.6 | 5.83; 5.76 |
| Rare Transfer at RB | Standard | 0.560 | 18.42; 15.75 | +2.7 | 6.10; 5.69 |
| Rare Transfer at LB | Standard | 0.588 | 16.72; 13.90 | +2.8 | 5.67; 5.38 |
| +4 power at QB, O-line, CB (9 AP of stat upgrades) | Standard | 0.618 | 18.75; 14.94 | +3.8 | 6.19; 5.65 |
| **Rare Transfers at QB, O-line, CB** (12 AP) | Standard | **0.650** | 19.52; 14.37 | **+5.2** | 6.36; 5.52 |
| Very Rare at QB, O-line, CB, stats only | Standard | 0.787 | 22.70; 12.23 | +10.5 | 6.85; 5.20 |
| **Very Rare at QB, O-line, CB, with perks** (18 AP) | Standard | **0.865** | 25.33; 11.76 | **+13.6** | 6.82; 5.24 |
| Very Rare at all 8, with perks | Standard | 0.998 | 39.43; 2.48 | +37.0 | 8.46; 2.77 |
| nothing (baseline) | Hard | 0.258 | 12.77; 20.41 | −7.6 | 5.26; 6.38 |
| **Rare Transfers at QB, O-line, CB** | Hard | **0.482** | 16.46; 17.32 | −0.9 | 5.94; 6.01 |
| **Very Rare at QB, O-line, CB, with perks** | Hard | **0.662** | 21.75; 15.21 | +6.5 | 6.45; 5.81 |

Reading it: per AP, a Rare Transfer is now close to today's best stat
upgrade (three Rare Transfers, 12 AP: +5.2 margin; three +4 Power upgrades,
9 AP: +3.8), with a perk change on top. Very Rare stays clearly stronger, as
its rarity and 6 AP price intend. QB moves least because it shares Deep
Pass, whose gain depends mostly on the breakaway roll and the incompletion
chance. A realistic run sees about two Transfer offers (§5.2), so most runs
end with zero to two Transfers.

At the first proposal's +15% / +25% the same three Rare Transfers gave 0.755
against Standard and 0.547 against Hard, and three Very Rare with perks 0.863
and 0.752. That is why the lower values were approved.

### 8.3 Each Very Rare perk

One Very Rare Transfer at that position only, measured at the first
proposal's +25% stats (the perk's own effect barely depends on the stats).
"Perk effect" = margin with the perk minus margin with the same stats and no
perk. Fires are per game for the team that carries the perk; the intended
tier for all eight is **rare / big moment: about 0.3-1.0 a game** (the
existing rare band is 0-2).

| Perk | Limit tested | Fires / game | Average size of one firing | Win rate: stats only → with perk | Perk effect (margin) | Verdict |
|---|---|---|---|---|---|---|
| T1 Short Memory | 1/game | 0.30 | one turnover erased | 0.557 → 0.585 | +1.3 | In band. |
| T2 Second Gear | 1/half | 1.86 | +19.6 yards | 0.665 → 0.695 | +1.5 | Fires nearly every half. |
| T2 Second Gear | **1/game** | **0.98** | +20.5 yards | 0.665 → 0.677 | +0.3 | **Approved**: about once every game. |
| T3 Spectacular Grab | 1/game | 0.52 | first down (needed 9.0 yards on average) | 0.655 → 0.690 | +0.9 | In band. |
| T4 Push the Pile, first version (runs, ≤3 yards, gains of 0+) | 1/half | 0.03 | +1.0 yard | 0.685 → 0.688 | +0.0 | Almost never fires. |
| T4 Push the Pile, **wider** (§4.4) | 1/half | **0.27** | +3.2 yards to the line | 0.685 → 0.695 | +0.5 | **Approved**; still the weakest. |
| T4 Push the Pile, wider, ≤5 yards | 1/half | 0.33 | +3.2 yards | 0.685 → 0.693 | +0.6 | Fallback if playtests find it invisible. |
| T5 Wrecking Ball | 1/half | 1.92 | −8.6 yards on the play | 0.573 → 0.698 | +3.9 | Too strong. |
| T5 Wrecking Ball | **1/game** | **1.00** | −8.6 yards | 0.573 → 0.640 | +2.1 | **Approved.** |
| T6 Film Study | 1/half | 2.02 | one 3rd down stopped | 0.645 → 0.693 | +2.5 | Fires every half. |
| T6 Film Study | **1/game** | **1.00** | one 3rd down stopped | 0.645 → 0.682 | +1.6 | **Approved.** |
| T7 House Call | 1/game | 0.36 | touchdown from 52 yards out on average | 0.637 → 0.660 | +1.3 | In band. |
| T8 Angle Tackle | 1/half | 0.91 | −23.4 yards (most saved touchdowns) | 0.655 → 0.715 | +2.1 | In band. |

Fire rates at the approved +20% stats, all eight Very Rare at once (one
team): Short Memory 0.40, Second Gear 1.00, Spectacular Grab 0.39, Push the
Pile 0.19, Wrecking Ball 1.00, Film Study 1.00, House Call 0.27, Angle Tackle
0.81 per game.

The AI-vs-AI decks call few short-yardage runs and few Play-Action passes, so
T2 and T4 read lower here than they will in a human deck built around runs;
T5 and T6 read higher against a run-heavy human. The perk effects of +0.3 to
+1.5 are within about one noise width of zero; the fire rates are exact
counts.

### 8.4 The built game

`scripts/measure_football_balance.py --skip-plays` (300 games per difficulty,
Team A Standard; `--transfers` gives Team A Transfers at their base stats).
With no Transfers the numbers are unchanged from before the build.

| Team A gets | vs Easy | vs Standard | vs Hard | Points A; B vs Standard | Yards/snap vs Standard |
|---|---|---|---|---|---|
| nothing | 0.677 | 0.500 | 0.280 | 16.70; 15.72 | 5.68 |
| Rare Transfers at QB, O-line, CB | 0.797 | 0.707 | 0.450 | 20.30; 14.17 | 5.93 |
| Very Rare Transfers at QB, O-line, CB | 0.913 | 0.833 | 0.677 | 25.26; 11.85 | 6.06 |

Very Rare perk fires per game, all eight on Team A (600 games): Film Study
1.00, Second Gear 0.99, Wrecking Ball 0.98, Angle Tackle 0.87, Spectacular
Grab 0.37, Short Memory 0.35, House Call 0.30, Push the Pile 0.15. The Rare
row reads higher than the prototype's 0.650 (different seeds and samples;
about one noise width).

### 8.5 Run length

No new per-play decisions: all eight perks fire by themselves, and Rare
perks are today's perks. The only new step is the shop's YES/NO popup, about
twice a run. Run length is unchanged. (Transfers make games more lopsided,
which can shorten a match a little; nothing measured here suggests more
snaps.)

## 9. Saves

**In short.** Save format 8. Nothing in an old save changes; the migration
step only bumps the version (it exists so the rule "every payload change has
a step and a test" holds). New fields are optional and absent in old saves.

| What | Stored as | Where |
|---|---|---|
| A Transfer player | `FootballPlayer.to_save_data` adds `"transfer": "rare"` or `"very_rare"`, only when set; its rolled stats, name, and `player_type_id` as today. | Shop roster; match rosters (`team_a` / `team_b`), the Challenge snapshot. |
| Its type | `player_type_id`: a specialist id (Rare) or one of the 8 new `transfer_*` ids (Very Rare). | Same. |
| The "transferred" flag | The `transfer` key above. Load validates: `very_rare` requires a `transfer_*` type at the right position; `rare` requires a specialist type; a `transfer_*` type without `very_rare` raises `UnsupportedSave`. | Same. |
| One Transfer per position | Derived from the roster's flags (no separate record). | — |
| Offers and purchases | Card ids `transfer_rare_<type_id>` / `transfer_very_rare_<position>` in `offers`, `purchased`, `player_offer_purchased` (existing lists). Unknown ids raise `UnsupportedSave`. | Shop. |
| Offer stats (the spread) | New optional shop key `transfer_offer_stats`: `{"<transfer card id>": [power, volatility %, stamina %]}` for each visible Transfer offer, whole numbers (a card id is unique in an offer). Load checks every Transfer offer has an entry inside its base ± spread, and no entry exists for any other card (else `UnsupportedSave`). Absent = no Transfer offers. | Shop. |
| Lost upgrades | Already removed from `run_purchased_upgrades` / `pending_player_upgrades` at purchase; nothing extra. | Shop. |
| Perk activations | Existing `[kind, team, value?, applied?]` with the 8 new kind values. | Match events. |
| Shop RNG | Unchanged format; the Rare type pick and the stat roll are more draws on it, saved as today. | Run. |

- `CURRENT_SCHEMA_VERSION` 7 → 8, `_migrate_7_to_8` returns the payload
  unchanged (dict-only), registered in `MIGRATIONS`, with a test that a
  version-7 fixture loads and plays on identically.
- An old save restored mid-shop keeps its saved offers; later draws (Next
  Day, the next visit) include Transfers from week 4. A restored version-8
  run continues exactly like an uninterrupted one (the type pick and stat
  roll use the saved shop RNG, and visible offers keep their saved stats).
- A version-8 save opened by an older build is refused as "newer" (existing
  behavior; never overwritten or deleted).

## 10. Decisions (approved 2026-11-28)

1. **Stats spread: approved, the draft spread** (§2.3), rolled per offer on
   the shop RNG and saved with the offer. (The first proposal recommended
   fixed stats.)
2. **Reference player:** the position's best **overall** specialist (§2.1).
3. **Confirm popup: yes**, always, kick-menu YES/NO style, asking "Are you
   sure you want to replace your POSITION - PLAYER TYPE?" (§1.5).
4. **A Rare Transfer can be the type you already have:** yes.
5. **Offer frequency:** one entry per position in the Rare and Very Rare
   pools (≈1.9 offers per full run, §5.2).
6. **Partner required:** no, for all eight Very Rare perks; the partner link
   gives only the +10% bonus.
7. **Very Rare perk limits:** T1, T2, T3, T5, T6, T7 once per game; T4, T8
   once per half (§8.3).
8. **Per-position record:** derived from the roster's `transfer` flag, not a
   separate saved list.
9. **Appearance:** keep the old player's skin tone and jersey colors and add
   the Transfer gear.
10. **AI interim:** none until step 6 (§7).
11. **Very Rare perk values:** Second Gear's 8-yard trigger, Push the Pile's
    4-yard distance and wider trigger, and Angle Tackle's 10-yard catch are
    starting values to revisit after playtests (ranges: 6-10, 3-5, 8-15).
    Push the Pile is the weakest of the eight with AI-style decks; it could
    go to 5 yards if playtests find it invisible.
12. **Names:** the type and perk names in §4.1, unless changed before the
    build (keep the ids stable once built).
13. **Transfer strength: approved, +10% / +20%** over the best specialist
    (the first proposal recommended +15% / +25%; §8.2 shows both).

## 11. Build plan

Ordered for the implementation prompt; each step ships with its tests.
Commit nothing until reviewed.

1. **Engine catalog** (`football.py`, `football_player_catalog.py`).
   - Add the 8 `FootballPlayerPerkKind` values.
   - Add `TRANSFER_PLAYER_TYPES` (8 `FootballPlayerType`s, partners per
     §4.1, base stats = the Very Rare base) **outside** `PLAYER_TYPES_BY_POSITION`
     so drafts never offer them, but inside `PLAYER_TYPES_BY_ID` and
     `PLAYER_TYPES_BY_PERK`.
   - Add `TRANSFER_GAIN = {"rare": 0.10, "very_rare": 0.20}` and
     `TRANSFER_BASE_STATS[position][tier]` computed from the reference rule
     (or as the §2.1 literal numbers checked against it at import);
     `roll_transfer_stats(position, tier, rng)` using the draft spread (share
     the clamping with `roll_prospect`); `transfer_player(position, tier,
     type_id, stats)`; and `FootballPlayer.transfer` (`None` / `"rare"` /
     `"very_rare"`) with validation.
   - Extend `_validate_catalog`: every perk kind belongs to exactly one type
     (48 + 8); perk names unique per side; every Very Rare roll beats the
     Rare base; every Rare roll beats the reference specialist's base; the
     worst Rare roll is within 0.5 score of the best drafted roll (§2.1).
   - Tests: catalog counts, ids, stats table, validation failures, draft
     offers never include `transfer_*`.
2. **Shop** (`football_shop.py`).
   - `FootballTransfer` data (position, tier, type id) on `FootballShopCard`
     (`transfer=`), 48 Rare + 8 Very Rare catalog cards in the player-upgrade
     catalog, `eligible` = game ≥ 4 and the position has no Transfer.
   - `_draw_card`: Transfer entries per open position in the Rare / Very Rare
     pools, the shop-RNG type pick, then the stat roll, kept per slot (saved
     as `transfer_offer_stats`); at most one Transfer per position in the
     visible offer; Next Day and slot unlocks roll fresh offers.
   - `buy_card`: replace the player (`transfer_player` with the slot's rolled
     stats), drop that position's run and pending upgrades, mark PURCHASED.
   - `FootballShopSlotState` (or the card view) exposes the rolled stats.
   - `FootballShopState`: a `transfer_loss(position)` helper listing what
     would be lost (for the card, inspect panel, and popup).
   - Tests: gate (weeks 1-3 none, 4-13 yes, playoffs yes), odds with a seeded
     RNG, one per position, all eight filled, Next Day, same-day exclusion,
     pending removal blocks, lost upgrades, Bye Week and future AP unaffected,
     restored shop identical.
3. **Controller** (`football_controller.py`): pass-through only (purchases go
   through `buy_card`); expose the transfer tier in the run state for the UI.
   Test the save point after a Transfer.
4. **Perks** (`football_perk_context.py`, `football_simulator.py`).
   - T6 in `estimate_perk_inputs` (counter step, after Silent Count; Silent
     Count skips that snap).
   - T1, T3 in the swap step; T2, T5 after the big-play roll; T8 after the
     caps; T3's spot and T4 in the offense spot step; T7 at the interception
     return. All through `history.used` and recorded activations.
   - Leave all eight out of the scheme-keyed sets; add a test that asserts it
     and that none reveals the call (blind estimate identical across calls,
     callouts shown).
   - Tests per perk: trigger, effect, limit and refresh (halftime, overtime),
     two-point tries ignored, Challenge doesn't refund, each listed
     interaction (Pass Pro, Tip Drill, Keep Read, Fall Forward, Hold the
     Line, Last Line, Contain, Deep Lock, Silent Count, Ball-Hawk), restored
     match identical.
5. **Wording** (`src/ui/football_player_perks.py`): card lines, full rules,
   callouts, Play Log, T6 preview note; extend the 60-character and
   text-fit tests.
6. **UI art and screens.**
   - `player_art.py`: `transfer=` overlay (visor, gold stripe and trim) with
     per-asset helmet boxes; ribbon helper in `football_ui_kit.py`.
   - `football_shop_view.py`: Transfer card face with the rolled stats;
     `football_inspect.py`: Transfer panel with the loss list; confirm popup
     (shared YES/NO panel) in the shop coordinator, with Esc/outside-click
     handling, worded "Are you sure you want to replace your QB - Mesh
     Reader?" plus the joins/leaves line (§1.5).
   - `football_depth_chart.py` (shop and match popup), main-menu portraits,
     perk-tray TRANSFER tag.
   - Tests: headless rendering, text fit (the longest question: "replace
     your Linebackers - Green-Dog Blitzer" and "replace your Cornerbacks -
     Underneath Bracket"), popup wording for every position, popup flow (YES
     buys, NO/Esc/outside spends nothing), Depth Chart after a Transfer.
7. **AI hook** (`football_ai.py`): `generate_opponent_roster(transfers=())`
   and `FootballTransferPick`, unused by default; a test that it builds the
   right players and is deterministic. No AI roster change.
8. **Saves** (`src/persistence/migrations.py`): version 8, no-op
   `_migrate_7_to_8`, tests for an old save, a save with Transfer offers
   (their rolled stats survive), a save with a Transfer player (shop and
   mid-match), and the load validation.
9. **Measurement** (`scripts/measure_football_balance.py`): add the eight
   kinds to `INTENDED_TIERS` (rare) and an option that gives Team A Transfers
   at chosen positions, so §8 can be re-measured on the built game.
10. **Docs:** AGENTS.md (a Transfers bullet: shop gate, tiers, the +10% /
    +20% stats rule and spread, the confirm popup, one per position, the eight perks in the resolution order and their
    secret-defense status, save format 8), SYSTEM_MAP.md (catalog, shop,
    perks, art, tests), FUTURE_WORK.md (tick step 5, note the AI hook for
    step 6 and the provisional perk values), and this file's status.
