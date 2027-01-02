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
## How much stamina someone has left is counted in whole parts of 960, so that every cost and rest is exact: everyone starts a match with 960, and a bar is
## 240. A screen shows bars or a percent (percent()). A player's rating says how fast he tires: play_cost() on offense, lead_cost() leading a scheme.
const FULL := 960
const BAR := 240  # also what comes back between your drives, and for a defensive drive a defender sits out
const SNAP_REST := 120  # what comes back for a snap sat out on offense
const BAR_POWER := 20  # what each bar lost costs, and less for less: 2 yards
const SLOW_RATING := 70  # from here to 100 a cost shrinks slowly, to nothing
const MOST_RATING := 100  # a higher one saves nothing more
const NEVER := -1000  # the "rating" of someone who never loses any
const RATINGS := [60, 50, 40]  # drafted players': strong, normal, weak
const STOPPED_YARDS := 3  # the most a play can gain and still be STOPPED
const SCHEME_STOP := 5
const SCHEME_GIVE := 4
const AVERAGE_POWER := 50
const MOST_CHANCE_PUSH := 10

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


## "more" is everything that helps it against the play it stops.
static func read_scheme(family: int, more := 0) -> Dictionary:
	return {family = family, stops = SCHEME_STOP + more, same = false}


static func scheme_yards(scheme: Dictionary, play: int) -> int:
	if play == scheme.family:
		return -scheme.stops
	return SCHEME_GIVE if play == OPPOSITES[scheme.family] else 0


static func power_yards(power: int, against: int) -> int:
	var yards := (absi(power - against) + 5) / 10
	return yards if power >= against else -yards


## What one play takes from the offense player who runs it: 2 bars with a rating of 40, 1 bar with 60, half a bar with 70, nothing with 100.
static func play_cost(rating: int) -> int:
	return 4 * lead_cost(rating)


## What one play takes from the defender who leads the scheme: a quarter of that, because he faces them all.
static func lead_cost(rating: int) -> int:
	if rating == NEVER:
		return 0
	return 3 * (80 - rating) if rating <= SLOW_RATING else maxi(0, MOST_RATING - rating)


## As a screen says it, to a whole percent. Something is never said to be nothing.
static func percent(stamina: int) -> int:
	return maxi((stamina * 100 + FULL / 2) / FULL, int(stamina > 0))


## A rating as every screen says it.
static func rating_words(rating: int) -> String:
	return "MAX" if rating == NEVER else str(rating)


## Power lost by someone with this much stamina left, to a whole point.
static func tired_power(stamina: int) -> int:
	return ((FULL - stamina) * BAR_POWER + BAR / 2) / BAR


## What being tired leaves of an extra chance: the same share as his stamina. The one place it is rounded, to whole percents.
static func left_of(extra: int, stamina: int) -> int:
	return (extra * stamina + FULL / 2) / FULL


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


## Everything a card shows, and exactly what its snap rolls. "who" is {power, against (both as tired as they are), full_power, stamina, scheme (empty for a
## blind reading), yards (the bonuses: what coaches, perks, and the card move), what they add: max_yards, big_play, turnover, miss, and loss}.
## A very tired player's power shows as 0 and never less, but he still loses every yard.
## "inside" is never for a screen: it could tell the rival's scheme.
static func read_card(family: int, who: Dictionary) -> Dictionary:
	var matchup := power_yards(who.power, who.against)
	if who.scheme:
		matchup += scheme_yards(who.scheme, family)
	return pushed({family = family, power = maxi(0, who.power), full_power = who.full_power, stamina = who.stamina, inside = who}, matchup)


## The window moves with "matchup", the scheme and the two players' power, and is held to its bar. Then the bonuses move it from there, so one
## always shows unless the window is at that end of its bar. More max yards moves the bar's end and the window's top alike.
static func pushed(card: Dictionary, matchup: int) -> Dictionary:
	var play: Dictionary = PLAYS[card.family]
	var moved := card.duplicate()
	var more: Dictionary = card.inside.duplicate()
	more.matchup = matchup
	moved.inside = more
	var held := clampi(matchup, play.low + 1 - play.spread - play.middle, play.high - 1 + play.spread - play.middle)
	var middle: int = play.middle + held + more.yards
	var change := clampi(matchup + more.yards, -MOST_CHANCE_PUSH, MOST_CHANCE_PUSH)
	moved.range_high = play.high + more.max_yards
	moved.low = maxi(play.low, mini(middle - play.spread, play.high - 1))
	moved.high = mini(play.high, maxi(middle + play.spread, play.low + 1)) + more.max_yards
	moved.big_play = _chance(play.big_play, change, more.big_play)
	moved.turnover = _chance(play.turnover, -change, more.turnover)
	moved.miss = _chance(play.miss, -2 * change, more.miss)
	moved.loss = _chance(play.loss, -change, more.loss)
	_make_room(moved)
	return moved
