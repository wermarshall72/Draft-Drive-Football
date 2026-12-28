extends RefCounted
## The numbers as they were when the looks were compared (step 0), so those pictures still open. Only looks/ uses this.
## What a card gains and risks right now, and what a scheme does to it. No state, dice, or screen here.
## The same rules and numbers as docs/rules/practice-match.md (src/engine/practice_rules.py).

enum { INSIDE_RUN, OUTSIDE_RUN, SHORT_PASS, DEEP_PASS }
const FAMILIES := [INSIDE_RUN, OUTSIDE_RUN, SHORT_PASS, DEEP_PASS]
const NAMES := ["INSIDE RUN", "OUTSIDE RUN", "SHORT PASS", "DEEP PASS"]
const LEADS := ["O-LINE", "RB", "QB", "WR"]
const DEFENDERS := ["D-LINE", "LB", "SAFETY", "CB"]
## Each play's opposite beats the scheme that stops it.
const OPPOSITES := [DEEP_PASS, SHORT_PASS, OUTSIDE_RUN, INSIDE_RUN]

const HALF_SECONDS := 480
const FULL_BARS := 4
const RED_ZONE_START := 80
const SCHEME_STOP := 5
const SCHEME_GIVE := 4
const TIRED_SCHEME_BARS := 2
const AVERAGE_POWER := 50
const MOST_CHANCE_PUSH := 10

## The range (low to high) never changes; an even matchup lands within "spread" of "middle".
const PLAYS := [
	{low = 1, high = 9, middle = 5, spread = 1, big_play = 5, big_yards = [10, 30], turnover = 2, miss = 0, loss = 3, loss_yards = [1, 2], seconds = 30},
	{low = -1, high = 12, middle = 6, spread = 2, big_play = 9, big_yards = [10, 40], turnover = 3, miss = 0, loss = 6, loss_yards = [2, 4], seconds = 30},
	{low = 2, high = 14, middle = 8, spread = 2, big_play = 7, big_yards = [10, 30], turnover = 3, miss = 25, loss = 3, loss_yards = [3, 6], seconds = 25},
	{low = 4, high = 22, middle = 13, spread = 4, big_play = 10, big_yards = [15, 45], turnover = 4, miss = 45, loss = 6, loss_yards = [4, 8], seconds = 25},
]

const EFFECT_LINES := {
	"GROWS": "+1 YARD EACH USE", "COPIES": "+1 YARD PER 2 IN DECK", "REPEAT": "+2 IF JUST PLAYED", "SWITCH": "+2 AFTER A RUN",
	"RED ZONE": "+3 INSIDE THE 20", "LAST 2:00": "HALF THE CLOCK", "WEAR DOWN": "NEXT SCHEME STOPS +2", "FRESH LEGS": "COSTS NO STAMINA",
}


static func is_run(family: int) -> bool:
	return family <= OUTSIDE_RUN


static func effect_line(family: int, effect: String) -> String:
	if effect == "SWITCH":
		return "+2 AFTER A " + ("PASS" if is_run(family) else "RUN")
	return EFFECT_LINES.get(effect, "")


## "GOOD", "OK", or "BAD": how a play does against a scheme.
static func play_rating(play: int, scheme: int) -> String:
	return "BAD" if play == scheme else "GOOD" if play == OPPOSITES[scheme] else "OK"


static func read_scheme(family: int, used_last_drive: bool, wear_down: int) -> Dictionary:
	var tired := TIRED_SCHEME_BARS if used_last_drive else 0
	return {family = family, stops = maxi(0, SCHEME_STOP - tired + wear_down), bars = FULL_BARS - tired}


static func scheme_yards(scheme: Dictionary, play: int) -> int:
	if play == scheme.family:
		return -scheme.stops
	return SCHEME_GIVE if play == OPPOSITES[scheme.family] else 0


## "now" is {spot, clock, last_play (-1 for none), uses, copies}.
static func bonus_yards(family: int, effect: String, now: Dictionary) -> int:
	match effect:
		"GROWS": return now.uses
		"COPIES": return now.copies / 2
		"REPEAT": return 2 if now.last_play == family else 0
		"SWITCH": return 2 if now.last_play >= 0 and is_run(now.last_play) != is_run(family) else 0
		"RED ZONE": return 3 if now.spot >= RED_ZONE_START else 0
	return 0


static func power_yards(power: int, against: int) -> int:
	var yards := (absi(power - against) + 5) / 10
	return yards if power >= against else -yards


static func _chance(normal: int, moved_by: int) -> int:
	if normal == 0:
		return 0
	var moved := (absi(moved_by) + 1) / 2
	return maxi(1, normal + (moved if moved_by > 0 else -moved))


## Everything a card shows, and exactly what its snap rolls. "scheme" is empty for a blind reading. "perks" adds
## {window, big_play, turnover} on top.
static func read_card(family: int, effect: String, now: Dictionary, power: int, against: int, half_bars: int, scheme: Dictionary, perks := {}) -> Dictionary:
	var play: Dictionary = PLAYS[family]
	var tired := power - 10 * ((2 * FULL_BARS - half_bars) / 2)
	var bonus := bonus_yards(family, effect, now)
	var push: int = power_yards(tired, against) + bonus + perks.get("window", 0)
	if not scheme.is_empty():
		push += scheme_yards(scheme, family)
	var halved: bool = effect == "LAST 2:00" and now.clock <= 120
	var card := {family = family, effect = effect, power = tired, full_power = power, half_bars = half_bars,
		seconds = (play.seconds + 1) / 2 if halved else play.seconds, effect_on = bonus > 0 or halved or effect in ["WEAR DOWN", "FRESH LEGS"]}
	card = pushed(card, push)
	card.big_play += perks.get("big_play", 0)
	card.turnover += perks.get("turnover", 0)
	return card


static func pushed(card: Dictionary, push: int) -> Dictionary:
	var play: Dictionary = PLAYS[card.family]
	var moved := card.duplicate()
	var middle: int = play.middle + push
	var change := clampi(push, -MOST_CHANCE_PUSH, MOST_CHANCE_PUSH)
	moved.push = push
	moved.low = maxi(play.low, mini(middle - play.spread, play.high - 1))
	moved.high = mini(play.high, maxi(middle + play.spread, play.low + 1))
	moved.big_play = _chance(play.big_play, change)
	moved.turnover = _chance(play.turnover, -change)
	moved.miss = _chance(play.miss, -2 * change)
	moved.loss = _chance(play.loss, -change)
	return moved
