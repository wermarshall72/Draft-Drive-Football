extends RefCounted
## What a card gains and risks right now, and what a scheme does to it. No state, dice, or screen here.
## The numbers are explained in docs/rules/match.md.

enum { INSIDE_RUN, OUTSIDE_RUN, SHORT_PASS, DEEP_PASS }
const FAMILIES := [INSIDE_RUN, OUTSIDE_RUN, SHORT_PASS, DEEP_PASS]
const NAMES := ["INSIDE RUN", "OUTSIDE RUN", "SHORT PASS", "DEEP PASS"]
const LEADS := ["O-LINE", "RB", "QB", "WR"]
const DEFENDERS := ["D-LINE", "LB", "SAFETY", "CB"]
## Each play's opposite beats the scheme that stops it.
const OPPOSITES := [DEEP_PASS, SHORT_PASS, OUTSIDE_RUN, INSIDE_RUN]

const HAND_SIZE := 3
const HALF_SECONDS := 480
const FULL_BARS := 4  # everyone's, at the start of a drive
const BAR_POWER := 20  # what each whole bar lost costs: 2 yards
## A player's stamina is how fast he tires: the half bars a play costs him, and the yards a defender's scheme loses when it is
## used twice in a row. Nothing brings either under the GOOD one, except what stops the cost altogether.
const STAMINA := ["GOOD", "NORMAL", "BAD"]
const PLAY_COSTS := {GOOD = 1, NORMAL = 2, BAD = 4}
const TIRED_COSTS := {GOOD = 1, NORMAL = 2, BAD = 3}
const STAMINA_STEP := 20  # on screen, stamina is a number like power: 100 loses nothing, and each half bar a play costs is 20 less
const STOPPED_YARDS := 3  # the most a play can gain and still be STOPPED
const SCHEME_STOP := 5
const SCHEME_GIVE := 4
const AVERAGE_POWER := 50
const MOST_CHANCE_PUSH := 10
const TIRED_SCHEME_QUARTERS := 2  # a tired scheme's defender loses half of his extra turnover chance

## The range (low to high) never changes; an even matchup lands within "spread" of "middle".
const PLAYS := [
	{low = 1, high = 9, middle = 5, spread = 1, big_play = 5, big_yards = [10, 30], turnover = 2, miss = 0, loss = 3, loss_yards = [1, 2], seconds = 30},
	{low = -1, high = 12, middle = 6, spread = 2, big_play = 9, big_yards = [10, 40], turnover = 3, miss = 0, loss = 6, loss_yards = [2, 4], seconds = 30},
	{low = 2, high = 14, middle = 8, spread = 2, big_play = 7, big_yards = [10, 30], turnover = 3, miss = 25, loss = 3, loss_yards = [3, 6], seconds = 25},
	{low = 4, high = 22, middle = 13, spread = 4, big_play = 10, big_yards = [15, 45], turnover = 4, miss = 45, loss = 6, loss_yards = [4, 8], seconds = 25},
]


static func is_run(family: int) -> bool:
	return family <= OUTSIDE_RUN


## "GOOD", "OK", or "BAD": how a play does against a scheme.
static func play_rating(play: int, scheme: int) -> String:
	return "BAD" if play == scheme else "GOOD" if play == OPPOSITES[scheme] else "OK"


## How a rival play went against your scheme: "stopped", "slowed", "beaten", or "". Every screen asks this, and nothing else.
static func matchup(play: int, scheme: int, yards: int, to_go: int) -> String:
	if play == scheme:
		return "stopped" if yards <= STOPPED_YARDS and yards < to_go else "slowed"
	return "beaten" if play == OPPOSITES[scheme] else ""


## "lost" is what being tired costs it, in yards; "more" is everything that helps it.
static func read_scheme(family: int, lost: int, more: int) -> Dictionary:
	return {family = family, stops = maxi(0, SCHEME_STOP - lost + more), bars = FULL_BARS - lost}


static func scheme_yards(scheme: Dictionary, play: int) -> int:
	if play == scheme.family:
		return -scheme.stops
	return SCHEME_GIVE if play == OPPOSITES[scheme.family] else 0


static func power_yards(power: int, against: int) -> int:
	var yards := (absi(power - against) + 5) / 10
	return yards if power >= against else -yards


## How an offense player's stamina is said: GOOD is 80, NORMAL 60, BAD 20. Only words: what tires him is the half bars.
static func stamina(half_bars_a_play: int) -> int:
	return maxi(0, 100 - STAMINA_STEP * half_bars_a_play)


static func bars_lost(half_bars: int) -> int:  # whole ones
	return (2 * FULL_BARS - half_bars) / 2


static func tired_power(half_bars: int, bar_power := BAR_POWER) -> int:
	return bar_power * bars_lost(half_bars)


## What being tired leaves of an extra chance, once it has lost this many quarters. The one place it is rounded, to whole percents.
static func left_of(extra: int, quarters: int) -> int:
	return (extra * (4 - quarters) + 2) / 4


static func _chance(normal: int, moved_by: int, extra: int) -> int:
	if normal == 0:
		return 0
	var moved := (absi(moved_by) + 1) / 2
	return maxi(1, maxi(1, normal + (moved if moved_by > 0 else -moved)) + extra)


## The only limit on chances: together they are never over 100%. An incompletion makes room first, then a loss or sack, then the
## smaller of big play and turnover. So a 100% big play leaves room for nothing else.
static func _make_room(card: Dictionary) -> void:
	var over: int = card.big_play + card.turnover + card.miss + card.loss - 100
	for chance in ["miss", "loss"] + (["big_play", "turnover"] if card.big_play < card.turnover else ["turnover", "big_play"]):
		var less := clampi(over, 0, card[chance])
		card[chance] -= less
		over -= less


## Everything a card shows, and exactly what its snap rolls. "who" is {power, against, half_bars, scheme (empty for a
## blind reading), yards (moved by coaches, perks, and the card), what they add: max_yards, big_play, turnover, miss, loss, and
## maybe bar_power}. A very tired player's power shows as 0 and never less, but every bar still costs him its whole 2 yards.
## "inside" is never for a screen: it could tell the rival's scheme.
static func read_card(family: int, who: Dictionary) -> Dictionary:
	var tired: int = who.power - tired_power(who.half_bars, who.get("bar_power", BAR_POWER))
	var push: int = power_yards(tired, who.against) + who.yards
	if who.scheme:
		push += scheme_yards(who.scheme, family)
	return pushed({family = family, power = maxi(0, tired), full_power = who.power, half_bars = who.half_bars, inside = who}, push)


## The window moves with "push", and never leaves the range. More max yards moves the range's end and the window's top alike.
static func pushed(card: Dictionary, push: int) -> Dictionary:
	var play: Dictionary = PLAYS[card.family]
	var moved := card.duplicate()
	var more: Dictionary = card.inside.duplicate()
	more.push = push
	moved.inside = more
	var middle: int = play.middle + push
	var change := clampi(push, -MOST_CHANCE_PUSH, MOST_CHANCE_PUSH)
	moved.range_high = play.high + more.max_yards
	moved.low = maxi(play.low, mini(middle - play.spread, play.high - 1))
	moved.high = mini(play.high, maxi(middle + play.spread, play.low + 1)) + more.max_yards
	moved.big_play = _chance(play.big_play, change, more.big_play)
	moved.turnover = _chance(play.turnover, -change, more.turnover)
	moved.miss = _chance(play.miss, -2 * change, more.miss)
	moved.loss = _chance(play.loss, -change, more.loss)
	_make_room(moved)
	return moved
