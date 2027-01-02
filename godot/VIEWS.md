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
| POWER (red only when tired, and never below 0) and BIG PLAY %, each in its own box | How good he is right now |
| The word STAMINA with four bars that fill to the real amount, red through orange and yellow to green | Why a play is getting worse: 20 power, 2 yards, for each bar lost. On a picked card, what its play will take turns hollow, with the percent |
| A special card's name and line | Why this copy differs |
| Score, half, and clock | How much risk you need; kept small |
| PUNT (4th down) and FIELD GOAL (4th down, or any down in the last 2:00 of a half) | They are also choices |
| Your coaches at the right: the two head coaches, and a row for each assistant under them. With a card picked, the ones changing it are gold with what they add; the rest dim | What your team adds, and to which plays |
| A CHALLENGE in the hand: lit when your last play or missed field goal can be undone, gray until then | It is also a choice |
| At the left, the deck as a stack with its number, and the discard pile with its last card face up | What may still come |

The kick buttons stand in the rival's end zone, whose name is hidden meanwhile. Everything around the cards stays where it is with three or four.

**Cards move:** a played card slides to the discard pile, and the next slides out of the deck and turns over. SHUFFLED shows on the deck when the discard pile goes back in. A press skips it.

Asked for (point, or first tap): the player's name and perk (its tag gold when it counts now, else gray), the play's matrix, loss or sack yards, big play yards, and seconds used. A Challenge: ONCE A GAME, and the play it would undo.
Asked for (button): PLAYBOOK, pause, and the discard pile's list, newest first, a used Challenge marked USED.
Never shown: which cards are left in the deck, or their order. The deck can't be pressed.
Removed: anything about the rival's scheme or their defenders' power, in words or color.

## Defense: "Which scheme?"

| Always shown | Why it helps choose |
|---|---|
| The rival's two labels | The best clue to what they will run |
| Four schemes: name, symbol, and the play each STOPS | What you are choosing between |
| What beats each one | The risk |
| The leader's face, power (red when tired), and perk | He faces every play of the drive |
| STAMINA with the same four bars; on a picked scheme, what one play will take turns hollow, with "-9% A PLAY" | Who needs a rest, and how long he will last |
| STOPS 2 MORE YARDS in gold, when a scheme upgrade, a coach, or a WEAR DOWN play makes the scheme stronger (a perk says its own) | Why one stops more this drive |
| Score, half, clock, and where they start | How much a score would hurt; kept small |
| Your coaches, as on offense | Which scheme they help |

Asked for (point, or first tap): the scheme's matrix, in place of its picture. A coach: its name and one line, on either side of the ball.
The piles and PLAYBOOK stay. A Challenge that can still be played stands small and lit in the far end zone.
Hidden: your hand, and every offense number.

## Result: "What happened, and why?"

| Always shown | Why |
|---|---|
| One headline: the yards, or INCOMPLETION, TURNOVER, SACK, TOUCHDOWN | What happened |
| A big close-up of the player, the play, the yards, BIG PLAY!, and the perk | Who did it and how |
| One solid yellow arrow to the ball's new spot | What it means for the drive |
| On rival plays: STOPPED! (3 yards or fewer, no first down), SLOWED, or how it beat your scheme | Whether your choice worked |

While the rival has the ball their plays run on their own in a list, with SKIP. Above it, my leader's STAMINA bars drop after each play, and his power stands on his picture, so I see him tire. The big close-up comes only when the drive ends, with one button: TAKE BALL.

The coaches who had a part in it flash.

A Challenge that can still be played stands lit beside the result, one even with two in hand.

Hidden: the other cards' details, until the next choice.
Never shown: that the rival's scheme helped or hurt your play, or which defender your player faced.

## After a touchdown: "Kick, or go for 2?"

KICK (always good) and GO FOR 2, over the touchdown. GO FOR 2 shows your hand from the 3, with KICK INSTEAD until a card is played.

## Coin toss: "Heads or tails?", then "Ball first?"

HEADS and TAILS, a quick spin that a tap skips, then RECEIVE and KICK if you won. The rival's two labels show here too.

# The run's screens

In the look the user picked (`docs/mockups/godot/step4/round3/`). Coach pick, draft, shop, and result show the season's progress bar (DRAFT in a plate of its own, then the weeks, then the playoffs) and PAUSE on top.

**Colors:** everything for the offense is red and everything for the defense is blue: players, plays, schemes, upgrades, coaches' pictures in the shop, and a rival's two labels. Runs and
passes differ only by symbol. In the draft the picked player's color is bright and the others' faded. The match has the same colors.

**Pressing:** a mouse points for details, a finger taps for them (or slides over a list). An offer, a coach, or a locked slot is selected first, and its box has the button that does it; a press
elsewhere cancels. A press while something moves only finishes the movement. PAUSE and Esc work on every screen of a run.

## Shop: "What do I buy with my AP?"

| Always shown | Why it helps choose |
|---|---|
| My AP, and each offer's price; an offer I can't have is dim, its price red, or it says why (SELL A COACH FIRST) | What I can afford |
| Each offer: its kind, what it does, its picture, and its rarity as a thick colored border with its name on a tab, dashed for a Transfer; one I bought is dark under a gray BOUGHT stamp | What I am choosing between |
| A play: the small card of the match's discard pile, with my own player, and its bonus in words beside it. Without one it is called BASIC SHORT PASS, and nothing is beside it. Challenge: its own small card | Which play it is, and who would run it |
| Slots 5 and 6, faint, with their price on the offers' yellow plate; slot 6's is red until slot 5 is open | Another way to spend AP |
| My eight players with power, and my five coach spots with their lines | What the offers would add to |
| The week, wins, losses, and the next opponent's name and labels | What I am getting ready for |
| NEXT DAY with its price, PLAYBOOK, DEPTH CHART, START MATCH | The other choices |

Asked for (point, or first tap): a player upgrade's stats before and after; a Transfer beside the player he replaces, and which upgrades are lost; a coach's SELL and what it pays; one of my players' card from the DEPTH CHART, under all eight. Only one box is open at a time.
Left out: the next opponent's power numbers. Never shown: anything about their defenders or scheme.

## Draft: "Who do I want?"

Always shown: my two coaches with their lines, three big faces with perk, line, and three stats, stamina for both sides (a small arrow where one is above or below average), which pick this is, who I have with his power, and one DRAFT button.
Asked for: the whole card of a player I drafted.

## Coach pick: "Which two coaches?"

Always shown: three coaches a side with picture, name, and line; HIRED on the two I picked; HIRE STAFF, gray until both are.

## Match result: "Did I win, and how is my season going?"

Always shown: WIN or LOSS between both helmets, names, and scores, seven team stats with bars, a tile a week (green for a win, red for a loss, its bar in the rival's color, the latest edged in gold), my record, losses out of three, and one button.
Left out: the next opponent, who is at the top of the shop one press later.
It comes after the match's own final score, whose one button says FINISH GAME.

After a Bye Week: BYE WEEK, no score, and the season. In the playoffs the season box shows the three rounds.

## Main menu: "Continue, or start again?"

Always shown: CONTINUE with the week, record, and difficulty of my run (only when there is one), NEW RUN with its three difficulties, COLLECTION, SETTINGS, QUIT (not on an iPhone), my team with EDIT, and a stadium at night whose flags, crowd, and lights move. A message about a damaged or newer save stands under my team.
Asked for: "are you sure", when a new run would end the one I have.

## Team page: "Who are we?"

Always shown: the helmet in my color over my name, the name to type, twelve colors, DONE.

## Playbook: "What is in my deck?" and Pick a card: "Which one?"

Always shown: a column for each play with its number of cards, a small match card for each different one (face, symbol, red name band, a gold strip with a special card's name and line, its upgrades in green), how many I have (X2), and my four schemes with their upgrades. A column with more cards than fit scrolls.
Special cards (CHALLENGE) stand beside the title, with how many and what they do; while picking a card, in a row under the plays.
In a match it is the same: it never says what is left to draw.
Pick a card: the picked one is gold and says PICKED, one that can't be picked is dim and says why, and the button does it.

## Depth chart: "Who do I have?"

Always shown: both head coaches, all eight players with perk, stats, and every upgrade bought, and the assistant coaches, each with its line.

## Bracket: "Who is next?"

Always shown: the three rounds with every team's seed, helmet, and name, a W for each winner, my matches in my color, the next one edged in gold, and one button to its shop.
Left out: scores, and anything about how strong a rival is.

## Endings: CHAMPIONS, ELIMINATED, FIRED

Always shown: my helmet, my record, NEW RUN (same difficulty) and MENU. FIRED and ELIMINATED show how far I got, a tile a week and round with its score. CHAMPIONS shows the trophy, the three playoff scores, and my eight players; its paper falls for 4 seconds; a press skips it.

## Pause, settings, and "are you sure" (boxes over a screen)

Pause: KEEP PLAYING, COLLECTION, RETURN TO MENU, QUIT RUN, and the settings. Settings: FULL SCREEN (not on an iPhone) and PLAYTEST LOG. MUSIC and SOUND come in step 6.

## Collection: "What is in the game?"

Always shown: four tabs (CARDS, PLAYERS, COACHES, UPGRADES) with everything in the game, and a box about the one pointed at or tapped: its line, and its rarity, first week, and price. BACK returns to exactly where I was, also in the middle of a match.
Never shown: anything about my rival.

## Try-out page (testing only)

Five tabs turn any item on, with its line. Pressing a player's UPGRADE goes through every kind and size. PLAY starts a match with that team. It opens with `match.tscn`, not on the way into the game. Back to it: PLAYBOOK, the final result, or Esc.

# Where things are

| File | What |
|---|---|
| `rules/match.gd` | The match: state, dice, decisions. Knows nothing about the screen |
| `rules/play_rules.gd`, `perks.gd`, `teams.gd`, `rival_ai.gd`, `dice.gd` | Card numbers, the one table of items, teams, the rival's choices, seeded chance |
| `rules/season.gd`, `shop.gd`, `shop_items.gd`, `rivals.gd` | The run: draft, season, and playoffs; the shop; its prices and chances; how strong each week's rival is |
| `game.gd`, `game.tscn` | The game: which screen a run needs, every decision, pause, and the change between screens |
| `saving/saved_run.gd`, `profile.gd`, `safe_file.gd`, `playtest_log.gd` | The saved run; the team and settings; writing a file safely; the playtest log |
| `parts/parts.gd` | Every color and every part, drawn once; `parts_page.tscn` shows them all |
| `parts/card_parts.gd` | The match's cards, deck, and discard pile, on top of `parts.gd` |
| `parts/screen_parts.gd` | The parts the run's screens share, on top of `card_parts.gd` |
| `screens/page.gd` | What every screen shares: its layers, cards that lift, and what is pressed |
| `screens/menu.gd`, `team.gd`, `playbook.gd` (also pick a card), `depth.gd`, `bracket.gd`, `ending.gd` (all three), `collection.gd` | One screen each |
| `screens/boxes.gd` | The boxes over a screen: pause, settings, "are you sure" |
| `screens/shop.gd`, `offer.gd` | The shop, and one offer in it with its rarity border. A new card is drawn by `card_parts.gd`, a player's card by `depth.gd` |
| `screens/draft.gd`, `coaches.gd`, `result.gd` | The other screens |
| `tests/samples.gd` | The teams, weeks, and offers in the pictures, from the real rules |
| `make/screen_pictures.sh` | The game's real screens at three sizes, and side by side, into `docs/mockups/godot/step4c/built/`; also checks that everything fits |
| `make/play_runs.sh`, `tests/play_run.gd` | Whole runs through the real screens by mouse and touch, closed and continued everywhere, compared with the same decisions without screens |
| `tests/smooth.gd` | Pictures a second in the shop and the match, and how many are drawn while nothing moves |
| `tests/test_shop_screen.gd` | What the shop really draws and does, by mouse and touch at three sizes: every new card, locked slots, and players' cards |
| `tests/test_stats.gd` | The match's stats, players' numbers against their cards, and the screens' views |
| `make/make_badges.py` | Assistant coach pictures and the team helmet, from the Python game's art, into `art/assistants/` and `art/helmet/` |
| `match_main.gd`, `match.tscn`, `try_out.gd` | The try-out page and one match, for testing only |
| `match_screen.gd` | What is on show, movement, mouse and touch |
| `make/check_rules.sh` | Every rules check, whole random runs, and the parts that are still the same compared with the Python game |
| `tests/test_items.gd`, `test_rules.gd`, `random_matches.gd`, `test_screen.gd` | Every row; the rules; matches with random items; where everything stands on the screen |
| `tests/test_special_cards.gd` | Every rule of a card that is no play |
| `tests/good_player.gd`, `new_player.gd`, `season_player.gd` | The two simulated players, and playing a whole run with one |
| `tests/test_season.gd`, `test_saving.gd`, `random_seasons.gd` | The run's rules and secrets; damaged, newer, and old saves (`tests/old_saves/`); random runs saved and loaded at any moment |
| `make/season.sh`, `make/seasons.sh` | One whole run in words; how runs end on each difficulty, for any simulated player, also one who favors one kind of upgrade or one player |
| `make/pictures.sh` | Every moment at three sizes, into `docs/mockups/godot/match/` |
| `make/step_pictures.sh` | Coaches, coin toss, Challenge, the discard pile, cards on the move, four cards, tired players, every special card, and the try-out page, into `docs/mockups/godot/step1/` |
| `make/first_hand.sh`, `tests/first_hand.gd` | How often a first hand's windows leave only one scheme the rival can be in |
| `make/measure.sh` | How much each coach, perk, play, upgrade, Transfer, trimmed card, or Challenge moves the good player's wins, and what many of one upgrade do together |
| `tests/play_window.gd` | Whole matches by mouse or touch in the real window |
| `looks/`, `main.tscn` | The looks that were compared; nothing in the match uses them |
