extends RefCounted
## The one table: every coach, perk, special card, and upgrade that acts in a match. The same row changes the numbers,
## writes the words, and lights up the coach, so they can't disagree. No item has code of its own.
##
## A row is [when it works, which plays, what it moves, how much]. An item with two effects has two rows.
## Whose plays: ANY, RUN, PASS, DEEP PASS, and FIELD GOAL are yours; RIVAL ... are theirs; SCHEME is your own defense.
## A player's upgrade comes in sizes: its name, then "2", "3", and "4". There is one for each rarity, but turnover starts at Uncommon.
## An offense player's perk and upgrades work for his own play, a card's row for that card, and a coach's for the whole team. A defender's work on
## every play of a drive whose scheme he leads, and only then.

const Rules = preload("res://rules/play_rules.gd")

const HEAD := "HEAD"
const ASSISTANT := "ASSISTANT"
const PERK := "PERK"
const CARD := "CARD"  # what makes a play card special
const SPECIAL := "SPECIAL CARD"  # a card that isn't a play
const CARD_UPGRADE := "CARD UPGRADE"
const PLAYER := "PLAYER"  # an upgrade for an offense player
const DEFENDER := "DEFENDER"  # ... and for a defender, or his scheme

const ONCE := "ONCE A GAME"

const TABLE := {
	HEAD: {
		"RUN HEAVY": [["ALWAYS", "RUN", "window", 1]],
		"PASS HEAVY": [["ALWAYS", "PASS", "window", 1]],
		"MANY PLAYS": [["FIRST USE THIS DRIVE", "ANY", "window", 1]],
		"SAME PLAY": [["SAME PLAY AGAIN", "ANY", "window", 3]],
		"4TH DOWN": [["4TH DOWN", "ANY", "window", 3], ["ALWAYS", "FIELD GOAL", "field_goal", 5]],
		"BIG HAND": [["START OF DRIVE", "ANY", "hand", 1]],
		"RUN WALL": [["ALWAYS", "RIVAL RUN", "window", -1]],
		"PASS WALL": [["ALWAYS", "RIVAL PASS", "window", -1]],
		"NEW DEFENSE": [["NOT USED LAST DRIVE", "SCHEME", "stops", 2]],
		"SAME DEFENSE": [["USED LAST DRIVE", "RIVAL PLAY", "window", -2]],
		"TAKEAWAYS": [["ALWAYS", "RIVAL PLAY", "turnover", 1]],
		"WEAR DOWN": [["ALWAYS", "RIVAL PLAY", "rival_stamina", -20]],
	},
	ASSISTANT: {
		"TWO-MINUTE DRILL": [["ALWAYS", "ANY", "power", 8]],
		"FRONT SEVEN FILM": [["ALWAYS", "SCHEME", "power", 8]],
		"FOURTH-QUARTER CONDITIONING": [["ALWAYS", "ANY", "stamina", 10]],
		"IRON LUNGS": [["ALWAYS", "SCHEME", "stamina", 10]],
		"GO-FOR-IT COACH": [["4TH DOWN", "ANY", "window", 2]],
		"GROUND GAME": [["ALWAYS", "RUN", "window", 1]],
		"BALANCED ATTACK": [["SWITCH", "ANY", "window", 1]],
		"VERTICAL THREAT": [["ALWAYS", "DEEP PASS", "max_yards", 10]],
		"OPEN FIELD": [["ALWAYS", "RUN", "big_play", 5]],
		"BOMBS AWAY": [["ALWAYS", "PASS", "big_play", 6]],
		"BALL-SECURITY CLINIC": [["ALWAYS", "PASS", "turnover", -3]],
		"AIR SHOW": [["ALWAYS", "PASS", "miss", -6]],
		"RUN STUFFERS": [["ALWAYS", "RIVAL RUN", "loss", 8]],
		"PASS BLANKET": [["ALWAYS", "RIVAL PASS", "miss", 8]],
	},
	PERK: {
		"CLUTCH": [["4TH DOWN", "ANY", "window", 4]],
		"BROKEN RECORD": [["SAME PLAY AGAIN", "ANY", "window", 3]],
		"WILD CARD": [["FIRST USE THIS DRIVE", "ANY", "window", 2]],
		"IRON MAN": [["ALWAYS", "ANY", "free", 1]],
		"HOME RUN": [["ALWAYS", "ANY", "big_play", 8]],
		"SURE HANDS": [["ALWAYS", "ANY", "turnover", -3]],
		"CLOSER": [["AHEAD", "RIVAL PLAY", "window", -2]],
		"LAST STAND": [["GOAL LINE", "RIVAL PLAY", "window", -3]],
		"BALL HAWK": [["ALWAYS", "RIVAL PLAY", "turnover", 2]],
		"BRUISER": [["ALWAYS", "RIVAL PLAY", "rival_stamina", -40]],
		"STUBBORN": [["USED LAST DRIVE", "RIVAL PLAY", "window", -3]],
		"SHAPESHIFTER": [["NOT USED LAST DRIVE", "SCHEME", "stops", 2]],
	},
	CARD: {
		"GROWS": [["EACH USE", "ANY", "window", 1]],
		"COPIES": [["EACH 2 IN DECK", "ANY", "window", 1]],
		"REPEAT": [["SAME PLAY AGAIN", "ANY", "window", 3]],
		"SWITCH": [["SWITCH", "ANY", "window", 2]],
		"RED ZONE": [["RED ZONE", "ANY", "window", 4]],
		"LAST 2:00": [["LAST 2:00", "ANY", "half_clock", 1]],
		"WEAR DOWN": [["ALWAYS", "ANY", "next_scheme", 4]],
		"FRESH LEGS": [["ALWAYS", "ANY", "free", 1], ["ALWAYS", "ANY", "big_play", 8]],
	},
	SPECIAL: {"CHALLENGE": [[ONCE, "NO PLAY", "undo", 1]]},
	CARD_UPGRADE: {"WINDOW": [["ALWAYS", "ANY", "window", 1]]},
	PLAYER: {
		"POWER": [["ALWAYS", "ANY", "power", 2]], "POWER 2": [["ALWAYS", "ANY", "power", 4]],
		"POWER 3": [["ALWAYS", "ANY", "power", 6]], "POWER 4": [["ALWAYS", "ANY", "power", 8]],
		"BIG PLAY": [["ALWAYS", "ANY", "big_play", 2]], "BIG PLAY 2": [["ALWAYS", "ANY", "big_play", 4]],
		"BIG PLAY 3": [["ALWAYS", "ANY", "big_play", 6]], "BIG PLAY 4": [["ALWAYS", "ANY", "big_play", 8]],
		"STAMINA": [["ALWAYS", "ANY", "stamina", 4]], "STAMINA 2": [["ALWAYS", "ANY", "stamina", 8]],
		"STAMINA 3": [["ALWAYS", "ANY", "stamina", 12]], "STAMINA 4": [["ALWAYS", "ANY", "stamina", 16]],
	},
	DEFENDER: {
		"POWER": [["ALWAYS", "SCHEME", "power", 2]], "POWER 2": [["ALWAYS", "SCHEME", "power", 4]],
		"POWER 3": [["ALWAYS", "SCHEME", "power", 6]], "POWER 4": [["ALWAYS", "SCHEME", "power", 8]],
		"TURNOVER": [["ALWAYS", "RIVAL PLAY", "turnover", 1]], "TURNOVER 2": [["ALWAYS", "RIVAL PLAY", "turnover", 2]],
		"TURNOVER 3": [["ALWAYS", "RIVAL PLAY", "turnover", 3]],
		"STAMINA": [["ALWAYS", "SCHEME", "stamina", 4]], "STAMINA 2": [["ALWAYS", "SCHEME", "stamina", 8]],
		"STAMINA 3": [["ALWAYS", "SCHEME", "stamina", 12]], "STAMINA 4": [["ALWAYS", "SCHEME", "stamina", 16]],
		"SCHEME": [["ALWAYS", "SCHEME", "stops", 1]],
	},
}
const NO_PLAY := -1
const FIELD_GOAL := -2
const RED_ZONE_START := 80
const GOAL_LINE_START := 70  # the rival is inside your 30
const LATE := 120
const FADES := ["big_play", "turnover"]  # extra chances that being tired cuts
const CHANCES := {"big_play": "BIG PLAY", "turnover": "TURNOVER", "miss": "INCOMPLETION", "loss": "LOSS"}


static func rows(kind: String, name: String) -> Array:
	return TABLE[kind][name] if name else []


static func names(kind: String, defense := false) -> Array:
	return TABLE[kind].keys().filter(func(name): return for_defense(kind, name) == defense)


static func for_defense(kind: String, name: String) -> bool:
	return rows(kind, name)[0][1].begins_with("RIVAL") or rows(kind, name)[0][1] == "SCHEME"


# -- plays and special cards -----------------------------------------------------------------


## The one place that says which cards are plays. Everything else in a deck is a special card: a row of SPECIAL, with NO_PLAY as its family.
static func is_play(card: Dictionary) -> bool:
	return not is_special(card.effect)


static func is_special(effect: String) -> bool:
	return TABLE[SPECIAL].has(effect)


static func card_kind(effect: String) -> String:
	return SPECIAL if is_special(effect) else CARD


## A special card that has been played, and can't be again in this match. "uses" are the match's, by card id.
static func is_used_up(card: Dictionary, uses: Dictionary) -> bool:
	return not is_play(card) and uses.has(card.id) and rows(SPECIAL, card.effect)[0][0] == ONCE


# -- what it does ----------------------------------------------------------------------------


## How many times a trigger counts right now: 0 when it isn't true. Each means one thing everywhere. "now" holds whichever
## of these matter: {spot (from the offense's own goal line), clock, down, last_play, plays (this drive), uses, copies,
## lead (the owner's), same_scheme}.
static func times(when: String, family: int, now: Dictionary) -> int:
	match when:
		"ALWAYS", "START OF DRIVE": return 1
		"SAME PLAY AGAIN": return int(now.get("last_play", NO_PLAY) == family)
		"SWITCH": return int(now.get("last_play", NO_PLAY) >= 0 and Rules.is_run(now.last_play) != Rules.is_run(family))
		"FIRST USE THIS DRIVE": return int(family not in now.get("plays", []))
		"4TH DOWN": return int(now.get("down", 0) == 4)
		"RED ZONE": return int(now.get("spot", 0) >= RED_ZONE_START)
		"GOAL LINE": return int(now.get("spot", 0) >= GOAL_LINE_START)
		"LAST 2:00": return int(now.get("clock", 999) <= LATE)
		"AHEAD": return int(now.get("lead", 0) > 0)
		"USED LAST DRIVE": return int(now.get("same_scheme") == true)
		"NOT USED LAST DRIVE": return int(now.get("same_scheme") == false)
		"EACH USE": return now.get("uses", 0)
		"EACH 2 IN DECK": return now.get("copies", 0) / 2
	return 0


static func _for_play(plays: String, family: int) -> bool:
	match plays:
		"FIELD GOAL": return family == FIELD_GOAL
		"DEEP PASS": return family == Rules.DEEP_PASS
		"RUN", "RIVAL RUN": return family >= 0 and Rules.is_run(family)
		"PASS", "RIVAL PASS": return family >= 0 and not Rules.is_run(family)
	return family >= 0


## An item's rows that can matter to this play, ready to ask about often: [when, its effect once].
static func ready(kind: String, name: String, family: int) -> Array:
	return rows(kind, name).filter(func(row): return _for_play(row[1], family)).map(func(row):
		return [row[0], {kind = kind, name = name, moves = row[2], by = row[3]}])


## Which of them count right now: [{kind, name, moves, by}].
static func active(readied: Array, family: int, now: Dictionary) -> Array:
	var found := []
	for one in readied:
		var count := 1 if one[0] == "ALWAYS" else times(one[0], family, now)
		if count == 1:
			found.append(one[1])
		elif count:
			found.append(one[1].merged({by = one[1].by * count}, true))
	return found


## {what it moves: how much, all added up}
static func totals(effects: Array) -> Dictionary:
	var sums := {}
	for one in effects:
		sums[one.moves] = sums.get(one.moves, 0) + one.by
	return sums


static func total(effects: Array, moves: String) -> int:
	return totals(effects).get(moves, 0)


## Whether an effect had a part in how a play ended: more big plays only in a big play, more turnovers only in a turnover,
## and everything else when the ball moved.
static func helped(effect: Dictionary, result: String) -> bool:
	match effect.moves:
		"big_play": return result == "big_play"
		"rival_stamina": return true
		"stamina": return result != "turnover"
	var bad: String = {"turnover": "turnover", "miss": "incompletion", "loss": "loss"}.get(effect.moves, "")
	return result == bad if bad and effect.by > 0 else result in ["gain", "big_play"]


# -- its words -------------------------------------------------------------------------------


static func _tag(row: Array) -> String:
	return row[1] if row[0] == "ALWAYS" and row[1] not in ["ANY", "SCHEME", "FIELD GOAL"] else row[0]


## The trigger: "4TH DOWN", "RIVAL RUN", or "ALWAYS".
static func when(kind: String, name: String) -> String:
	return _tag(rows(kind, name)[0]) if name else ""


## What happens, with its real numbers. "family" matters only to a card. "chance" is what being tired has left of an extra
## big play or turnover chance; without it, the line says all of it.
static func line(kind: String, name: String, family := 0, chance := -1) -> String:
	return ". ".join(rows(kind, name).map(func(row):
		return _words(kind, row if chance < 0 or row[2] not in FADES or row[3] < 0 else [row[0], row[1], row[2], chance], family)))


## Several upgrades of one player added up, a line for each thing they move: for where a line for each has no room.
static func summed(kind: String, names: Array) -> Array:
	var by := {}
	for name in names:
		for row in rows(kind, name):
			by[row[2]] = by.get(row[2], 0) + row[3]
	if by.has("free"):
		by.erase("stamina")
	return by.keys().map(func(moves): return _words(kind, ["ALWAYS", "ANY", moves, by[moves]], 0))


## All that makes a scheme stop more than it usually does, added up.
static func stops_more(by: int) -> String:
	return _words(DEFENDER, ["ALWAYS", "SCHEME", "stops", by], 0)


static func _words(kind: String, row: Array, family: int) -> String:
	var by: int = row[3]
	if kind == CARD:
		match row[0]:
			"EACH USE": return "%+d YARD%s EACH USE" % [by, "" if by == 1 else "S"]
			"EACH 2 IN DECK": return "%+d YARD PER 2 IN DECK" % by
			"SAME PLAY AGAIN": return "%+d IF JUST PLAYED" % by
			"SWITCH": return "%+d AFTER A %s" % [by, "PASS" if Rules.is_run(family) else "RUN"]
			"RED ZONE": return "%+d INSIDE THE %d" % [by, 100 - RED_ZONE_START]
		if row[2] == "free":
			return "USES NO STAMINA"
	var team := kind in [HEAD, ASSISTANT]
	var yards := "YARD" if absi(by) == 1 else "YARDS"
	var players := "" if not team else "DEFENSE PLAYERS " if row[1] == "SCHEME" else "OFFENSE PLAYERS "
	match row[2]:
		"window": return "%sWINDOW %+d %s" % ["RIVAL " if row[1].begins_with("RIVAL") and not _tag(row).begins_with("RIVAL") else "", by, yards]
		"max_yards": return "MAX YARDS %+d" % by
		"power": return "%s%+d POWER" % [players, by]
		"stamina": return "%s%+d STAMINA" % [players, by]
		"stops": return "STOPS %d MORE %s" % [by, yards]
		"rival_stamina": return "THEIR PLAYER %+d STAMINA" % by
		"free": return "NEVER LOSES STAMINA"
		"hand": return "HOLD %d CARDS, NOT %d" % [Rules.HAND_SIZE + by, Rules.HAND_SIZE]
		"field_goal": return "FIELD GOALS %+d%%" % by
		"next_scheme": return "NEXT SCHEME STOPS %+d" % by
		"half_clock": return "HALF THE CLOCK"
		"undo": return "UNDO YOUR LAST PLAY OR MISSED FIELD GOAL"
	return "%+d%% %s" % [by, CHANCES[row[2]]]


## What a coach on the sideline adds, as short as it can be said.
static func gain(effect: Dictionary) -> String:
	var by: int = effect.by
	match effect.moves:
		"window": return "%+d YARD%s" % [by, "" if absi(by) == 1 else "S"]
		"max_yards": return "%+d MAX YARDS" % by
		"power": return "%+d POWER" % by
		"stamina", "rival_stamina": return "%+d STAMINA" % by
		"stops": return "STOPS %+d" % by
		"hand": return "%+d CARD" % by
		"field_goal": return "%+d%% KICK" % by
	return "%+d%% %s" % [by, CHANCES[effect.moves]]
