# The 20 player perks: first measurements (plan step 25, 2026-12-24)

Starting values, so every perk helps and none runs away. Step 33 does the real balancing. Rules:
[rules/perks.md](rules/perks.md).

## How

`scripts/measure_player_perks.py`: two equal teams with the starting decks and no other perks. One
player on one team gets the perk (each position of its side in turn), the teams swap who starts,
and the computer plays both. 3,000 games a row, so the margin of error is ±1.8 points: a gap of
less than about 2.5 points between two perks may be luck.

    SDL_VIDEODRIVER=dummy PYTHONPATH=. .venv/bin/python scripts/measure_player_perks.py --games 3000

## Win rates

"Fired" is how often it worked per game. No perk wins 49.1%.

| Offense | Win rate (±1.8) | Fired | Defense | Win rate (±1.8) | Fired |
|---|---|---|---|---|---|
| Moneybags (4 AP saved) | 54.4% | 7.9 | Shapeshifter | 55.5% | 3.8 |
| Wild Card | 52.7% | 7.3 | Ball Hawk | 54.7% | 0.36 |
| Home Run | 52.7% | 0.91 | Brick Wall | 53.9% | 3.3 |
| Bulldozer | 52.2% | 4.3 | Closer | 53.4% | 2.8 |
| Broken Record | 51.9% | 2.2 | No-Fly | 51.7% | 3.0 |
| Sky High | 51.7% | 3.7 | Last Stand | 51.4% | 1.5 |
| Spark Plug | 50.9% | 3.6 | Bruiser | 51.3% | 8.5 |
| Clutch | 50.4% | 0.28 | Pickpocket | 50.1% | 0.45 |
| Clock Killer | 50.3% | 2.0 | Stubborn | 49.8% | 0.84 |
| Iron Man | 49.7% | always on | Bounty Hunter | 49.1% | 0.18 (0.53 AP) |

Offense averages 51.7%, defense 52.1%.

* **Changed after measuring:** Ball Hawk from 4 points to 3 (it won 56.2%), and Bruiser from half
  a bar to a whole one (50.3%).
* **The stand-in undersells the ones you play around.** It never repeats a play or a call on
  purpose, saves a 4th down for Clutch, or leans on one player, which are what Broken Record,
  Stubborn, Clutch, and Iron Man reward.
* Moneybags is measured with 4 AP saved (+2 yards). At its cap (8 AP, +4 yards) it wins 56.4%, the
  most of any perk, but that is two thirds of a shop left unspent. With nothing saved it does nothing.
* Bounty Hunter pays AP for later weeks, so one game can't show its worth.

## In whole seasons

Fired per game for each player who had it, both teams, 5,850 games (three difficulties):

Bruiser 8.0, Wild Card 6.0, Bulldozer 3.9, Shapeshifter 3.8, Sky High 3.3, Brick Wall 3.2,
Moneybags 2.9, No-Fly 2.8, Closer 2.8, Spark Plug 2.7, Broken Record 2.1, Clock Killer 1.7,
Last Stand 1.2, Stubborn 0.95, Home Run 0.78, Pickpocket 0.43, Ball Hawk 0.35, Clutch 0.32,
Bounty Hunter 0.21. Iron Man helps on every play it leads (7.8).

None is dead, but Bounty Hunter, Clutch, and Ball Hawk work about once every three to five games.

## Difficulty before and after

Season sample, 1,950 games each, ±2.2 points: the win rate of a stand-in for the human.

| Rival | Greedy stand-in, before → after | Standard stand-in, before → after |
|---|---|---|
| Easy | 52.9% → 52.8% | 54.7% → 52.2% |
| Standard | 51.7% → 52.1% | 50.7% → 51.9% |
| Hard | 40.0% → 40.1% | 42.6% → 40.7% |

No change beyond the margin. Easy rivals leave far more AP unspent (69 by week 12), so an Easy
rival's Moneybags is at its cap from early on.
