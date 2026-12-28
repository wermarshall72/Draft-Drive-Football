# The simpler game (decided 2026-12-27, after the playtest)

The first full playtest (Standard, 4-3, fired in week 7, 33 minutes, fun 1 to 3 of 5): better bones, but too confusing to
play again. This is what replaces it. Pictures: [mockups/simpler/](mockups/simpler/).

## Why it was confusing (measured on the real rules)

| Play result today | Average yards | Gains 6 or more | Gains nothing or loses |
|---|---|---|---|
| STOPPED | 2.5 | 19% | 44% |
| SLOWED | 5.2 | 39% | 26% |
| Open | 8.5 | 65% | 18% |

* A STOPPED play out-gains an open one 21% of the time, and a SLOWED run can gain 12 and a first down.
* A bought +1 yard makes a play beat an unboosted one 55% of the time instead of 50%: nobody can feel that.

## The rules (approved)

1. **Four plays, one player each.** O-line = Inside Run, RB = Outside Run, QB = Short Pass, WR = Deep Pass.
   Your deck is these four plus special cards with one effect each.
2. **A card shows exactly what it gains now.** Power is yards. The number already counts the rival's secret scheme, stamina,
   and every bonus. Nothing says which scheme it is.
3. **Luck that is left:** big plays, turnovers, incompletions, and sacks (or a run's small loss). Their chances show.
4. **Stamina is bars.** Each lost bar: 1 yard less and more turnover chance. Resting brings bars back.
5. **No defense cards.** Every defensive drive you pick one of the same four schemes, once, in a popup. A scheme used last drive is
   tired and weaker. The shop will sell scheme upgrades.
6. **Opposites.** A scheme stops its own play and gets beaten by that play's opposite; the other two are even.
   Inside Run <-> Deep Pass, Outside Run <-> Short Pass. A scheme shows both. It never shows the even ones.
7. **On offense you see only your offense hand.** Rival plays show STOPPED! or how they beat you, not math.
8. **Special cards look different without hovering** (look A): their own color and pattern, the effect written on the card, a thick
   rarity outline. Some offense cards make your next scheme stronger.
9. **Rivals show two words, not coaches:** RUN HEAVY or PASS HEAVY, and BLITZ HEAVY or COVERAGE HEAVY.
10. **Trim to what you can see:** one perk a player, your two head coaches, about 16 assistant coaches, 8 special effects, only
    ones that visibly change a number. No draw, discard, or energy cards, and no next-game upgrades (training only). Some may return.
11. Buttons say what happens: RETURN when they kick to you, KICKOFF when you kick off, PUNT when you punt.

Not decided by the user, filled in: Outside Run <-> Short Pass as the second pair of opposites (it follows from
Inside Run <-> Deep Pass), and that BLITZ means mostly run-stopping schemes and COVERAGE mostly pass-stopping ones.

## Starting numbers (a rough model, not the real engine)

Yards 4 / 5 / 5 / 7 (inside, outside, short, deep); a scheme takes 5 off its play and gives 3 to its opposite; each lost bar is
1 yard and 2 points of turnover chance; resting gives half a bar a play; hand of 4. Drives from your own 30, 5,000 each:

| Team | Touchdown, choosing well | Touchdown, choosing at random |
|---|---|---|
| Even deck | 55% | 21% |
| Run deck / pass deck | 37% / 36% | 21% / 18% |
| Almost all one play | 15% | 10% |
| Even deck, +1 / +2 / +3 yards on every play | 64 / 69 / 73% | 35 / 51 / 62% |

Against a run-heavy rival, picking a run scheme lets them score a touchdown on 9 to 15% of drives and a pass scheme on 50 to 57%. So choices
matter much more than today. Run and pass decks need their items to catch up with an even one.

## Build order

1. **New match only** (a separate PRACTICE MATCH; the current game and saves stay untouched). The user plays it and says if it makes sense.
2. Then, after that answer: the run, shop, draft, perks, coaches, rivals, saves, and Collection on the new rules.
3. A tutorial.
4. Then step 33's difficulty and odds.

## Changed after the first practice match (2026-12-27)

Agreed with the user, and it wins over the rules above. Details: [rules/practice-match.md](rules/practice-match.md).

* Rule 2: a card shows a range that never changes, with a green box where the play lands now, instead of one exact number.
* Players have power, and each always faces the same defender. The gap moves the box. Rival defenders' power is hidden.
* The chances follow the green box.
* Rule 6: each play and each scheme shows its own small matrix, OK squares included.
