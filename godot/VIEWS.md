# One question per view

Anything that doesn't help answer the question is hidden until asked for, or removed.

## Offense: "Which play?"

| Always shown | Why it helps choose |
|---|---|
| Down and yards to go | The yards you need |
| Ball and first-down line on the field | The same thing, as a picture |
| Three cards (four with Big Hand): play name and symbol | What you are choosing between |
| The WINDOW: its two numbers, and where it sits in the range | What you probably gain |
| Big play, turnover, and incompletion chances | What could go very right or wrong |
| The player's face | Who is in the play; every player has a perk, so always a face |
| The scheme it beats in a green shield, the one that stops it in red | The matrix's two big answers at a glance |
| Stamina bars, and power (red only when tired, and never below 0) | Why a play is getting worse: 20 power, 2 yards, for each bar lost. On a picked card, the bars its play will use turn hollow |
| A special card's name and line | Why this copy differs |
| Score, half, and clock | How much risk you need; kept small |
| PUNT (4th down) and FIELD GOAL (4th down, or any down in the last 2:00 of a half) | They are also choices |
| Your coaches on the sideline: head coaches left, assistants right. With a card picked, the ones changing it are gold with what they add (a head coach keeps his name); the rest dim | What your team adds, and to which plays |
| CHALLENGE, when your last play can be undone | It is also a choice |

With coaches, the kick buttons stand in the rival's end zone, whose name is hidden meanwhile. Three cards stand in the middle, and everything around them stays where it is with four.

Asked for (point, or first tap): the player's name and perk (its tag gold when it counts now, else gray), the play's matrix, loss or sack yards, big play yards, and seconds used.
Asked for (button): PLAYBOOK, pause.
Removed: anything about the rival's scheme or their defenders' power, in words or color.

## Defense: "Which scheme?"

| Always shown | Why it helps choose |
|---|---|
| The rival's two labels | The best clue to what they will run |
| Four schemes: name, symbol, and the play each STOPS | What you are choosing between |
| What beats each one | The risk |
| STRENGTH bars, one a yard, never a number (gray when tired, gold when boosted) | Why one stops more or less this drive |
| The defender's face, power, and perk | Which matchup is strong |
| Score, half, clock, and where they start | How much a score would hurt; kept small |
| Your coaches, as on offense | Which scheme they help |

Asked for (point, or first tap): the scheme's matrix, in place of its picture, and USED AGAIN: what using it two drives in a row costs, in yards and turnover chance. A coach: its name and one line, on either side of the ball.
Hidden: your hand, PLAYBOOK, and every offense number.

## Result: "What happened, and why?"

| Always shown | Why |
|---|---|
| One headline: the yards, or INCOMPLETION, TURNOVER, SACK, TOUCHDOWN | What happened |
| A big close-up of the player, the play, the yards, BIG PLAY!, and the perk | Who did it and how |
| One solid yellow arrow to the ball's new spot | What it means for the drive |
| On rival plays: STOPPED! (3 yards or fewer, no first down), SLOWED, or how it beat your scheme | Whether your choice worked |

While the rival has the ball their plays run on their own in a list, with SKIP. The big close-up comes only when the drive ends, with one button: TAKE BALL.

The coaches who had a part in it flash.

Hidden: the other cards' details, until the next choice.
Never shown: that the rival's scheme helped or hurt your play.

## After a touchdown: "Kick, or go for 2?"

KICK (always good) and GO FOR 2, over the touchdown. GO FOR 2 shows your hand from the 3, with KICK INSTEAD until a card is played.

## Coin toss: "Heads or tails?", then "Ball first?"

HEADS and TAILS, a quick spin that a tap skips, then RECEIVE and KICK if you won. The rival's two labels show here too.

# The run's screens (pictures only until step 4B)

Drawn by `make/screen_pictures.sh`, in the look the user picked. All four show the season's progress bar (DRAFT in a plate of its own, then the weeks, then the playoffs) and PAUSE on top.

**Colors:** everything for the offense is red and everything for the defense is blue: players, plays, schemes, upgrades, coaches' pictures in the shop, and a rival's two labels. Runs and
passes differ only by symbol. In the draft the picked player's color is bright and the others' faded. The match gets the same colors in step 4B.

## Shop: "What do I buy with my AP?"

| Always shown | Why it helps choose |
|---|---|
| My AP, and each offer's price; an offer I can't have is dim, its price red, or it says why (SELL A COACH FIRST) | What I can afford |
| Each offer: its kind, what it does, its picture, and its rarity as a thick colored border with its name on a tab; one I bought is dark under a gray BOUGHT stamp | What I am choosing between |
| Slots 5 and 6 with their unlock price | Another way to spend AP |
| My eight players with power, and my five coach spots with their lines | What the offers would add to |
| The week, wins, losses, and the next opponent's name and labels | What I am getting ready for |
| NEXT DAY with its price, PLAYBOOK, DEPTH CHART, START MATCH | The other choices |

Asked for (point, or first tap): a player upgrade's stats before and after; a Transfer beside the player he replaces, and which upgrades are lost; a coach's SELL and what it pays.
Left out: the next opponent's power numbers. Never shown: anything about their defenders or scheme.

## Draft: "Who do I want?"

Always shown: my two coaches with their lines, three big faces with perk, line, and three stats (a small arrow where one is above or below average), which pick this is, who I have with his power, and one DRAFT button.
Asked for: the whole card of a player I drafted.

## Coach pick: "Which two coaches?"

Always shown: three coaches a side with picture, name, and line; HIRED on the two I picked; HIRE STAFF, gray until both are.

## Match result: "Did I win, and how is my season going?"

Always shown: WIN or LOSS between both helmets, names, and scores, seven team stats with bars, a tile a week (green for a win, red for a loss, its bar in the rival's color, the latest edged in gold), my record, losses out of three, and one button.
Left out: the next opponent, who is at the top of the shop one press later.

## Try-out page (testing only)

Five tabs turn any item on, with its line. Pressing a player's UPGRADE goes through every kind and size. PLAY starts a match with that team. Back to it: PLAYBOOK, the final result, or Esc.

# Where things are

| File | What |
|---|---|
| `rules/match.gd` | The match: state, dice, decisions. Knows nothing about the screen |
| `rules/play_rules.gd`, `perks.gd`, `teams.gd`, `rival_ai.gd`, `dice.gd` | Card numbers, the one table of items, teams, the rival's choices, seeded chance |
| `rules/season.gd`, `shop.gd`, `shop_items.gd`, `rivals.gd` | The run: draft, season, and playoffs; the shop; its prices and chances; how strong each week's rival is |
| `saving/saved_run.gd` | The saved run, and all the file work |
| `parts/parts.gd` | Every part, drawn once; `parts_page.tscn` shows them all |
| `parts/screen_parts.gd` | The parts the run's screens share, on top of `parts.gd` |
| `screens/shop.gd`, `offer.gd` | The shop, and one offer in it with its rarity border |
| `screens/draft.gd`, `coaches.gd`, `result.gd` | The other screens |
| `screens/samples.gd` | The team, week, and offers in the pictures, from the real rules. The result's scores and stats are made up |
| `make/screen_pictures.sh` | Those screens at three sizes, and side by side, into `docs/mockups/godot/step4/round3/`; also checks that every offer fits |
| `tests/match_look.gd` | The match as it is and in the run's screens' look, which the user picked. Changes it only in memory; delete it once step 4B builds that look |
| `make/make_badges.py` | Assistant coach pictures and the team helmet, from the Python game's art, into `art/assistants/` and `art/helmet/` |
| `match_main.gd`, `try_out.gd` | What opens first, and the try-out page |
| `match_screen.gd` | What is on show, movement, mouse and touch |
| `make/check_rules.sh` | Every rules check, whole random runs, and 300 whole matches replayed against the Python game |
| `tests/test_items.gd`, `test_rules.gd`, `random_matches.gd`, `test_screen.gd` | Every row; the rules; matches with random items; where everything stands on the screen |
| `tests/good_player.gd`, `new_player.gd`, `season_player.gd` | The two simulated players, and playing a whole run with one |
| `tests/test_season.gd`, `test_saving.gd`, `random_seasons.gd` | The run's rules and secrets; damaged and newer saves; random runs saved and loaded at any moment |
| `make/season.sh`, `make/seasons.sh` | One whole run in words; how runs end on each difficulty, for any simulated player, also one who favors one kind of upgrade |
| `make/pictures.sh` | Every moment at three sizes, into `docs/mockups/godot/match/` |
| `make/step_pictures.sh` | Coaches, coin toss, Challenge, four cards, tired players, every special card, and the try-out page, into `docs/mockups/godot/step1/` |
| `make/measure.sh` | How much each coach, perk, play, upgrade, Transfer, or trimmed card moves the good player's wins, and what many of one upgrade do together |
| `tests/play_window.gd` | Whole matches by mouse or touch in the real window |
| `looks/`, `main.tscn` | The looks that were compared; nothing in the match uses them |
