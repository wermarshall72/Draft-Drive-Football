# One question per view

Anything that doesn't help answer the question is hidden until asked for, or removed.

## Offense: "Which play?"

| Always shown | Why it helps choose |
|---|---|
| Down and yards to go | The yards you need |
| Ball and first-down line on the field | The same thing, as a picture |
| Four cards: play name and symbol | What you are choosing between |
| The WINDOW: its two numbers, and where it sits in the range | What you probably gain |
| Big play, turnover, and incompletion chances | What could go very right or wrong |
| The player's face | Who is in the play; every player has a perk, so always a face |
| The scheme it beats in a green shield, the one that stops it in red | The matrix's two big answers at a glance |
| Stamina bars, and power (red only when tired) | Why a play is getting worse, and what using it costs |
| A special card's name and line | Why this copy differs |
| Score, half, and clock | How much risk you need; kept small |
| PUNT (4th down) and FIELD GOAL (4th down, or any down in the last 2:00 of a half) | They are also choices |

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

Asked for (point, or first tap): the scheme's matrix, in place of its picture.
Hidden: your hand, PLAYBOOK, and every offense number.

## Result: "What happened, and why?"

| Always shown | Why |
|---|---|
| One headline: the yards, or INCOMPLETION, TURNOVER, SACK, TOUCHDOWN | What happened |
| A big close-up of the player, the play, the yards, BIG PLAY!, and the perk | Who did it and how |
| One solid yellow arrow to the ball's new spot | What it means for the drive |
| On rival plays: STOPPED! or how it beat your scheme | Whether your choice worked |

While the rival has the ball their plays run on their own in a list, with SKIP. The big close-up comes only when the drive ends, with one button: TAKE BALL.

Hidden: the other cards' details, until the next choice.
Never shown: that the rival's scheme helped or hurt your play.

## After a touchdown: "Kick, or go for 2?"

KICK (always good) and GO FOR 2, over the touchdown. GO FOR 2 shows your hand from the 3, with KICK INSTEAD until a card is played.

# Where things are

| File | What |
|---|---|
| `rules/match.gd` | The match: state, dice, decisions. Knows nothing about the screen |
| `rules/play_rules.gd`, `perks.gd`, `teams.gd`, `rival_ai.gd`, `dice.gd` | Card numbers, perks (one row each), teams, the rival's choices, seeded chance |
| `parts/parts.gd` | Every part, drawn once; `parts_page.tscn` shows them all |
| `match_screen.gd` | What is on show, movement, mouse and touch |
| `make/check_rules.sh` | Every rules check, with 300 whole matches replayed against the Python game |
| `make/pictures.sh` | Every moment at three sizes, into `docs/mockups/godot/match/` |
| `tests/play_window.gd` | Whole matches by mouse or touch in the real window |
| `looks/`, `main.tscn` | The looks that were compared; nothing in the match uses them |
