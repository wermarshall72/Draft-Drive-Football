# Rival plans (plan step 32)

Every rival, on every difficulty, drafts and shops toward two plans: one for its offense head coach and one
for its defense head coach. This file has the plans and the measurements; the rules are in
[rules/ai.md](rules/ai.md). **A plan is secret:** no screen, save, or log names or hints at one.

* The table is `src/engine/football_rival_plans.py`. A rival's two plans come from the run's AI seed and its
  team id on their own random stream (`rival_plans`), so they stay the same all run, playoff rematch
  included, at every difficulty.
* The value model is `src/engine/football_ai_plan_values.py`.

## The plans

### Offense

| Head coach | Plan | Inside / Outside / Short / Deep | Players leading | Perks | Assistant coaches | Special cards |
|---|---|---|---|---|---|---|
| Run Heavy | `run_inside` | 50 / 30 / 15 / 5 | 2 | Bulldozer, Broken Record, Home Run | Ground Game, Open Field, Identity Offense, Run It Back | copies, grows |
| Run Heavy | `run_outside` | 30 / 50 / 5 / 15 | 2 | Bulldozer, Home Run, Clock Killer | Open Field, Identity Offense, Ground Game, Star Treatment | copies, red zone |
| Many Plays | `all_four` | 25 / 25 / 25 / 25 | all 4 | Wild Card, Home Run | Multiple Looks, Balanced Attack, Card Counter, Keep the Chains | new play, draws |
| Many Plays | `mix_it_up` | 35 / 15 / 35 / 15 | 2 | Wild Card, Iron Man | Balanced Attack, Multiple Looks, Star Treatment, Two-Minute Drill | new play, same lead |
| Pass Heavy | `throw_deep` | 15 / 5 / 35 / 45 | 2 | Sky High, Home Run | Bombs Away, Vertical Threat, Identity Offense, Air Show | copies, comeback |
| Pass Heavy | `throw_short` | 5 / 15 / 50 / 30 | 2 | Sky High, Broken Record, Spark Plug | Air Show, Identity Offense, Bombs Away, Ball-Security Clinic | copies, draws |
| Same Play | `repeat_runs` | 55 / 15 / 20 / 10 | 2 | Broken Record, Bulldozer, Iron Man | Run It Back, Ground Game, Open Field, Next Man Up | copies, grows |
| Same Play | `repeat_passes` | 20 / 10 / 55 / 15 | 2 | Broken Record, Sky High, Iron Man | Run It Back, Air Show, Bombs Away, Next Man Up | copies, grows |
| Same Play | `repeat_two` | 10 / 40 / 40 / 10 | all 4 | Broken Record, Home Run, Iron Man | Run It Back, Keep the Chains, Ground Game, Air Show | copies, grows |
| Star Player | `star_runner` | 35 / 35 / 20 / 10 | 1 star | Iron Man, Bulldozer, Home Run | Star Treatment, Next Man Up, Open Field, Fourth-Quarter Conditioning | same lead, breather, water break, second wind |
| Star Player | `star_passer` | 20 / 10 / 35 / 35 | 1 star | Iron Man, Sky High, Home Run | Star Treatment, Next Man Up, Bombs Away, Fourth-Quarter Conditioning | same lead, breather, water break, second wind |
| Big Hand | `draw_cards` | 30 / 20 / 30 / 20 | 2 | Spark Plug, Home Run, Wild Card | Card Counter, Star Treatment, Keep the Chains, Two-Minute Drill | draws, same lead, offensive draw, offensive draw discard |
| Big Hand | `always_an_answer` | 20 / 30 / 20 / 30 | all 4 | Wild Card, Spark Plug, Home Run | Card Counter, Multiple Looks, Balanced Attack, Two-Minute Drill | new play, draws, offensive draw, offensive draw discard |
| Big Saver | `save_and_run` | 40 / 25 / 20 / 15 | 2 | Moneybags, Bulldozer, Home Run | War Chest, Star Treatment, Open Field, Two-Minute Drill | saves 12 AP |
| Big Saver | `save_and_throw` | 15 / 20 / 40 / 25 | 2 | Moneybags, Sky High, Home Run | War Chest, Star Treatment, Bombs Away, Two-Minute Drill | saves 12 AP |
| 4th Down | `four_down_runs` | 45 / 20 / 25 / 10 | 2 | Clutch, Bulldozer, Home Run | Go-For-It Coach, Ground Game, Star Treatment, Two-Minute Drill | later downs |
| 4th Down | `four_down_passes` | 20 / 15 / 40 / 25 | 2 | Clutch, Sky High, Home Run | Go-For-It Coach, Special Teams Coach, Keep the Chains, Two-Minute Drill | later downs |

### Defense

The four shares are the plays its calls stop.

| Head coach | Plan | Inside / Outside / Short / Deep | Players leading | Perks | Assistant coaches | Special cards |
|---|---|---|---|---|---|---|
| Takeaways | `takeaways_deep` | 15 / 10 / 30 / 45 | 2 | Ball Hawk, Bounty Hunter, No-Fly | Takeaway Spark, Pass Rush, Pass Blanket, Front Seven Film | ball hunter |
| Takeaways | `takeaways_inside` | 45 / 30 / 15 / 10 | 2 | Ball Hawk, Bounty Hunter, Brick Wall | Takeaway Spark, Run Blitz, Run Stuffers, Front Seven Film | ball hunter |
| Same Defense | `same_inside_run` | 70 / 10 / 10 / 10 | 2 | Stubborn, Brick Wall | Film Loop, Bend Don't Break, Front Seven Film, Run Stuffers | same call, stays up |
| Same Defense | `same_outside_run` | 10 / 70 / 10 / 10 | 2 | Stubborn, Brick Wall | Film Loop, Bend Don't Break, Front Seven Film, Run Stuffers | same call, stays up |
| Same Defense | `same_short_pass` | 10 / 10 / 70 / 10 | 2 | Stubborn, No-Fly | Film Loop, Bend Don't Break, Front Seven Film, Pass Blanket | same call, stays up |
| Same Defense | `same_deep_pass` | 10 / 10 / 10 / 70 | 2 | Stubborn, No-Fly | Film Loop, Bend Don't Break, Front Seven Film, Pass Blanket | same call, stays up |
| Run Wall | `wall_then_short` | 10 / 10 / 55 / 25 | 2 | No-Fly, Closer | Run Stuffers, Pass Blanket, Identity Defense, Run Blitz | third down, strong early |
| Run Wall | `wall_then_deep` | 10 / 10 / 25 / 55 | 2 | No-Fly, Ball Hawk | Run Stuffers, Pass Rush, Identity Defense, Run Blitz | third down, stays up |
| Pass Wall | `wall_then_inside` | 55 / 25 / 10 / 10 | 2 | Brick Wall, Closer | Pass Blanket, Run Stuffers, Identity Defense, Pass Rush | strong early, third down |
| Pass Wall | `wall_then_outside` | 25 / 55 / 10 / 10 | 2 | Brick Wall, Ball Hawk | Pass Blanket, Run Blitz, Identity Defense, Pass Rush | strong early, stays up |
| New Defense | `change_all_four` | 25 / 25 / 25 / 25 | all 4 | Shapeshifter, Ball Hawk | Disguise, Bend Don't Break, Front Seven Film, Pass Blanket | new call |
| New Defense | `change_two` | 40 / 10 / 10 / 40 | 2 | Shapeshifter, Closer | Disguise, Bend Don't Break, Front Seven Film, Run Stuffers | new call |
| Hand Raid | `raid_outside` | 25 / 40 / 20 / 15 | 2 | Pickpocket, Brick Wall | Empty Hands, Run Stuffers, Front Seven Film, Bend Don't Break | punishes repeats, third down |
| Hand Raid | `raid_short` | 15 / 20 / 40 / 25 | 2 | Pickpocket, No-Fly | Empty Hands, Pass Blanket, Front Seven Film, Bend Don't Break | punishes repeats, third down |
| Wear Down | `tire_runners` | 40 / 30 / 15 / 15 | 2 | Bruiser, Brick Wall | Heavy Legs, Run Stuffers, Bend Don't Break, Front Seven Film | tires, stays up |
| Wear Down | `tire_passers` | 15 / 15 / 30 / 40 | 2 | Bruiser, No-Fly | Heavy Legs, Pass Blanket, Bend Don't Break, Front Seven Film | tires, stays up |
| Last Line | `goal_line_inside` | 45 / 25 / 20 / 10 | 2 | Last Stand, Brick Wall | Bend Don't Break, Run Stuffers, Front Seven Film, Run Blitz | goal line, first downs |
| Last Line | `goal_line_short` | 20 / 10 / 45 / 25 | 2 | Last Stand, No-Fly | Bend Don't Break, Pass Blanket, Front Seven Film, Pass Rush | goal line, first downs |

Why they look like this:

* No offense plans more than 55% of one play. Defenses go up to 70%: the player may find that and beat it.
* A head coach the player can see has defense plans that favor different plays, so the name doesn't give
  the defense away. Run Wall already hurts runs, so its plans stop passes, one short and one deep.
* 4th Down's and Big Hand's own items are weak, so their plans add items that help any team.

## How a rival uses its plan

* **What an item is worth** is what it adds to this team: its yards with the players, perks, coaches, and deck the
  team has, partly looking ahead to the finished deck (`PLAN_AHEAD`). The plan adds a pull on top (`PLAN_PULL`
  for cards, `PLAN_PERK_POWER` for perks, `PLAN_COACH_YARDS` for assistant coaches). A much better offer still wins.
* The difficulties follow it differently:

  | | Easy | Standard | Hard |
  |---|---|---|---|
  | Pull toward the plan's deck, yards a snap | 1.8 | 2.0 | 3.0 |
  | Share of a value looking ahead | 20% | 40% | 75% |
  | A fitting perk, extra power | 1 | 3 | 4.5 |
  | A fitting assistant coach, extra yards a game | 8 | 18 | 24 |
  | Random taste in the draft, power | 8 | 4 | 1.5 |
  | Random purchases | 25% | none | none |
  | Sells coaches, removes cards | no | yes | yes |

* **In a match** nothing reads the plan. A team plays its plan because of the cards, perks, and coaches it owns.

## Measurements (2026-12-27)

### Teams, before and after

`scripts/measure_rival_plans.py` (`--before` builds without plans), week 11. "Before" is measured against the plan
each rival would have had. *Off plan*: the share of the deck that would have to change to match it.

| Offense | Easy before | after | Standard before | after | Hard before | after |
|---|---|---|---|---|---|---|
| Runs, Run Heavy | 50%\* | 59% | 54% | 69% | 55% | 74% |
| Runs, Pass Heavy | 50%\* | 43% | 49% | 30% | 50% | 28% |
| Biggest play, Same Play | 35%\* | 37% | 41% | 49% | 44% | 48% |
| Main leader, Star Player | 33%\* | 40% | 34% | 48% | 36% | 53% |
| Off plan, all | .26 | .21 | .33 | .16 | .35 | .11 |
| Fitting perks (of 4) | 1.2 | 1.8 | 1.3 | 2.1 | 1.3 | 2.3 |
| Fitting assistant coaches | 0.7 | 0.6 | 0.8 | 1.6 | 0.8 | 2.0 |
| Fitting cards | 47% | 51% | 43% | 57% | 43% | 61% |

| Defense | Easy before | after | Standard before | after | Hard before | after |
|---|---|---|---|---|---|---|
| Biggest call, Same Defense | 34%\* | 43% | 34% | 52% | 34% | 60% |
| Run stops, Run Wall | 51%\* | 42% | 52% | 32% | 57% | 29% |
| Run stops, Pass Wall | 51%\* | 60% | 53% | 69% | 53% | 72% |
| Off plan, all | .29 | .21 | .29 | .11 | .30 | .08 |
| Fitting perks (of 4) | 0.9 | 1.3 | 0.9 | 1.4 | 1.0 | 1.7 |
| Fitting assistant coaches | 0.7 | 0.8 | 0.4 | 1.5 | 0.5 | 1.6 |
| Fitting cards | 40% | 49% | 39% | 54% | 39% | 59% |

\* all Easy rivals.

| | Easy before | after | Standard before | after | Hard before | after |
|---|---|---|---|---|---|---|
| Off plan, week 4 (offense / defense) | .23 / .28 | .21 / .25 | .25 / .29 | .16 / .22 | .26 / .29 | .15 / .20 |
| Off plan, week 8 (offense / defense) | .25 / .29 | .21 / .22 | .31 / .29 | .16 / .14 | .32 / .30 | .12 / .11 |
| Unspent AP, all | 54.5 | 4.9 | 1.5 | 4.5 | 3.7 | 5.5 |
| Unspent AP, Big Saver | 51.3 | 7.3 | 1.5 | 15.4 | 4.0 | 13.3 |
| Two rivals' offense decks differ by | .16 | .16 | .18 | .22 | .17 | .25 |
| Two rivals' defense decks differ by | .16 | .20 | .15 | .25 | .15 | .30 |
| Assistant coaches two rivals share (of 5) | 1.2 | 1.6 | 1.7 | 1.4 | 2.1 | 1.4 |

Two rivals with the same plan still differ (.12 to .15 of an offense deck, .07 to .15 of a defense deck).

### Win rates

`measure_football_balance.py --season`'s seasons, 40 of them (520 games) a row on the same seeds, give or take 4
points. The stand-ins shop like an ordinary team, without a plan. *Greedy* plays the card with the most yards
shown; *mixer* mixes plays.

| Stand-in wins | Before | After | After, by weeks 1-3 / 4-6 / 7-10 / 11-13 |
|---|---|---|---|
| Greedy, Easy | 58.3% | **75.6%** | 77.5 / 69.2 / 76.2 / 79.2 |
| Greedy, Standard | 52.1% | **47.5%** | 46.7 / 42.5 / 53.8 / 45.0 |
| Greedy, Hard | 41.5% | **41.0%** | 44.2 / 39.2 / 41.2 / 39.2 |
| Mixer, Easy | 58.7% | **78.5%** | 77.5 / 71.7 / 82.5 / 80.8 |
| Mixer, Standard | 53.7% | **48.3%** | 50.8 / 42.5 / 52.5 / 45.8 |
| Mixer, Hard | 44.4% | **43.3%** | 37.5 / 46.7 / 45.6 / 42.5 |

* Easy's power moved from -1 in week 1 and +3.75 from week 3 to **-16 and -8**. At its
  old power the greedy stand-in won only 55.6% against the new Easy builds (468 games). Standard's and Hard's power did not change.
* "After" also shows the stand-ins only what the player sees: yards that no longer give away the rival's deck
  (see "Secrecy").

### Plan by plan

How often a Standard or Hard rival with each plan beat the stand-ins (all plans: 55%; 98 to 410 games
a plan, so give or take 5 to 9 points):

* Offense: `save_and_run` 59%, `star_runner` 59%, `run_inside` 59%, `star_passer` 58%, `throw_short` 58%, `repeat_passes` 57%, `all_four` 55%, `mix_it_up` 55%, `draw_cards` 54%, `save_and_throw` 54%, `throw_deep` 53%, `repeat_two` 53%, `always_an_answer` 52%, `four_down_runs` 52%, `four_down_passes` 52%, `run_outside` 51%, `repeat_runs` 50%.
* Defense: `wall_then_inside` 63%, `wall_then_outside` 62%, `wall_then_deep` 59%, `same_inside_run` 58%, `same_outside_run` 58%, `takeaways_inside` 57%, `wall_then_short` 57%, `same_deep_pass` 56%, `change_two` 55%, `goal_line_short` 55%, `change_all_four` 54%, `goal_line_inside` 54%, `raid_outside` 54%, `takeaways_deep` 52%, `tire_runners` 51%, `tire_passers` 51%, `raid_short` 48%, `same_short_pass` 41%.

**One-play plans against a player who learns.** The *learner* always calls the defense that stops the rival's most
common play so far. With every Standard rival given the same plan (130 games each, give or take 9), the rival still won:
`run_inside` 48%, `run_outside` 52%, `throw_short` 58%, `repeat_runs` 55%, `repeat_passes` 51%. None collapses, so none was spread out further.

`same_short_pass` looks weakest. In a separate run where every rival had it (195 games) it won 50%, against 50-59% for
five other plans on the same seeds, so part of that is luck. Nothing was toned down.

### Building time

CPU time for one rival, 12 a row, before and after. The shop builds a rival one simulated visit per idle frame, so
the slowest visit is what a frame could feel.

| Rival | Week 13 typical | Slowest build | Slowest single visit |
|---|---|---|---|
| Easy | 52 -> 109 ms | 65 -> 127 ms | 15 -> 19 ms |
| Standard | 110 -> 131 ms | 118 -> 164 ms | 23 -> 22 ms |
| Hard | 134 -> 161 ms | 178 -> 179 ms | 25 -> 24 ms |

## Secrecy

* `tests/test_rival_plans.py` proves that only building a rival can ask for a plan; that no save or playtest log
  has one; and that the shop and a whole snap (choice, hover box, replay, Play Log) are the same pixels
  whatever the plan.
* **Found and fixed here:** the yards on the player's cards were averaged over the rival's real defense deck. That was
  harmless while every deck was about even, but a deck built against short passes would have shown lower
  short-pass yards. They now average a defense on each play evenly, and leave out the rival's five assistant
  coaches that work only against runs or only against passes (`calculate_preview_play_estimate`).
