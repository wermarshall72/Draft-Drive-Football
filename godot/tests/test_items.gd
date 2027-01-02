extends SceneTree
## Every item in the one table: its line, and that it moves exactly the numbers its line says, only when its trigger is
## true, and lights up its coach only then.   Godot --headless --path godot --script tests/test_items.gd

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
enum { IN, OUT, SHORT, DEEP }
const LEADER := 8  # last drive's scheme was the one that is called in these tests, for this play...
const OTHER := 9  # ... or it was another

## [kind, name, its full line, the cases]. A case is [play, what is going on, what moves]; nothing moving is {}.
## The numbers are written out here again on purpose: a changed table must fail.
const ITEMS := [
	["HEAD", "RUN HEAVY", "RUN: WINDOW +1 YARD", [[IN, {}, {window = 1}], [OUT, {}, {window = 1}], [SHORT, {}, {}], [DEEP, {}, {}]]],
	["HEAD", "PASS HEAVY", "PASS: WINDOW +1 YARD", [[IN, {}, {}], [OUT, {}, {}], [SHORT, {}, {window = 1}], [DEEP, {}, {window = 1}]]],
	["HEAD", "MANY PLAYS", "FIRST USE THIS DRIVE: WINDOW +1 YARD", [[IN, {}, {window = 1}], [IN, {plays = [1, 2]}, {window = 1}], [IN, {plays = [0, 2]}, {}]]],
	["HEAD", "SAME PLAY", "SAME PLAY AGAIN: WINDOW +3 YARDS", [[OUT, {plays = [1]}, {window = 3}], [OUT, {plays = [1, 0]}, {}], [OUT, {}, {}]]],
	["HEAD", "4TH DOWN", "4TH DOWN: WINDOW +3 YARDS. FIELD GOALS +5%", [[SHORT, {down = 4}, {window = 3, kick = 5}], [SHORT, {down = 3}, {kick = 5}]]],
	["HEAD", "BIG HAND", "START OF DRIVE: HOLD 4 CARDS, NOT 3", [[IN, {}, {hand = 1}]]],
	["HEAD", "RUN WALL", "RIVAL RUN: WINDOW -1 YARD", [[IN, {}, {window = -1}], [OUT, {}, {window = -1}], [SHORT, {}, {}]]],
	["HEAD", "PASS WALL", "RIVAL PASS: WINDOW -1 YARD", [[SHORT, {}, {window = -1}], [DEEP, {}, {window = -1}], [OUT, {}, {}]]],
	["HEAD", "NEW DEFENSE", "NOT USED LAST DRIVE: STOPS 2 MORE YARDS", [[IN, {}, {stops = 2}], [IN, {last_scheme = OTHER}, {stops = 2}], [IN, {last_scheme = LEADER}, {}]]],
	["HEAD", "SAME DEFENSE", "USED LAST DRIVE: RIVAL WINDOW -2 YARDS", [[IN, {last_scheme = LEADER}, {window = -2}], [OUT, {last_scheme = LEADER}, {window = -2}], [DEEP, {last_scheme = LEADER}, {window = -2}], [IN, {last_scheme = OTHER}, {}], [IN, {}, {}]]],
	["HEAD", "TAKEAWAYS", "RIVAL PLAY: +1% TURNOVER", [[IN, {}, {turnover = 1}], [DEEP, {}, {turnover = 1}]]],
	["HEAD", "WEAR DOWN", "RIVAL PLAY: THEIR PLAYER -20 STAMINA", [[IN, {}, {left = -240}], [DEEP, {}, {left = -240}], [IN, {left = 400}, {left = -40}], [IN, {fresh = true}, {}]]],
	["ASSISTANT", "TWO-MINUTE DRILL", "ALWAYS: OFFENSE PLAYERS +8 POWER", [[IN, {}, {power = 8}], [DEEP, {}, {power = 8}]]],
	["ASSISTANT", "FRONT SEVEN FILM", "ALWAYS: DEFENSE PLAYERS +8 POWER", [[IN, {}, {defender = 8}], [DEEP, {}, {defender = 8}]]],
	["ASSISTANT", "FOURTH-QUARTER CONDITIONING", "ALWAYS: OFFENSE PLAYERS +10 STAMINA", [[IN, {}, {left = 120}], [DEEP, {rating = 40}, {left = 120}], [IN, {rating = 100}, {}], [IN, {left = 200}, {}]]],
	["ASSISTANT", "IRON LUNGS", "ALWAYS: DEFENSE PLAYERS +10 STAMINA", [[IN, {}, {led = -30}], [IN, {last_scheme = IN}, {led = -30}], [DEEP, {rating = 40}, {led = -30}], [IN, {rating = 100}, {}]]],
	["ASSISTANT", "GO-FOR-IT COACH", "4TH DOWN: WINDOW +2 YARDS", [[DEEP, {down = 4}, {window = 2}], [DEEP, {down = 3}, {}]]],
	["ASSISTANT", "GROUND GAME", "RUN: WINDOW +1 YARD", [[IN, {}, {window = 1}], [OUT, {}, {window = 1}], [SHORT, {}, {}]]],
	["ASSISTANT", "BALANCED ATTACK", "SWITCH: WINDOW +1 YARD", [[IN, {plays = [2]}, {window = 1}], [SHORT, {plays = [1]}, {window = 1}], [IN, {plays = [2, 1]}, {}], [IN, {}, {}]]],
	["ASSISTANT", "VERTICAL THREAT", "DEEP PASS: MAX YARDS +10", [[DEEP, {}, {high = 10, range_high = 10}], [SHORT, {}, {}]]],
	["ASSISTANT", "OPEN FIELD", "RUN: +5% BIG PLAY", [[OUT, {}, {big_play = 5}], [SHORT, {}, {}]]],
	["ASSISTANT", "BOMBS AWAY", "PASS: +6% BIG PLAY", [[DEEP, {}, {big_play = 6}], [IN, {}, {}]]],
	["ASSISTANT", "BALL-SECURITY CLINIC", "PASS: -3% TURNOVER", [[SHORT, {}, {turnover = -2}], [DEEP, {}, {turnover = -3}], [OUT, {}, {}]]],
	["ASSISTANT", "AIR SHOW", "PASS: -6% INCOMPLETION", [[SHORT, {}, {miss = -6}], [DEEP, {}, {miss = -6}], [IN, {}, {}]]],
	["ASSISTANT", "RUN STUFFERS", "RIVAL RUN: +8% LOSS", [[IN, {}, {loss = 8}], [DEEP, {}, {}]]],
	["ASSISTANT", "PASS BLANKET", "RIVAL PASS: +8% INCOMPLETION", [[SHORT, {}, {miss = 8}], [IN, {}, {}]]],
	["PERK", "CLUTCH", "4TH DOWN: WINDOW +4 YARDS", [[SHORT, {down = 4}, {window = 4}], [SHORT, {down = 1}, {}]]],
	["PERK", "BROKEN RECORD", "SAME PLAY AGAIN: WINDOW +3 YARDS", [[IN, {plays = [2, 0]}, {window = 3}], [IN, {plays = [0, 2]}, {}]]],
	["PERK", "WILD CARD", "FIRST USE THIS DRIVE: WINDOW +2 YARDS", [[DEEP, {plays = [0]}, {window = 2}], [DEEP, {plays = [3, 0]}, {}]]],
	["PERK", "IRON MAN", "ALWAYS: NEVER LOSES STAMINA", [[IN, {}, {left = 360}], [IN, {rating = 40}, {left = 480}], [IN, {rating = 60}, {left = 240}]]],
	["PERK", "HOME RUN", "ALWAYS: +8% BIG PLAY", [[OUT, {}, {big_play = 8}]]],
	["PERK", "SURE HANDS", "ALWAYS: -3% TURNOVER", [[DEEP, {}, {turnover = -3}]]],
	["PERK", "CLOSER", "AHEAD: RIVAL WINDOW -2 YARDS", [[SHORT, {score = [7, 0]}, {window = -2}], [SHORT, {score = [7, 7]}, {}], [SHORT, {score = [0, 3]}, {}]]],
	["PERK", "LAST STAND", "GOAL LINE: RIVAL WINDOW -3 YARDS", [[IN, {spot = 70}, {window = -3}], [IN, {spot = 69}, {}]]],
	["PERK", "BALL HAWK", "RIVAL PLAY: +2% TURNOVER", [[DEEP, {}, {turnover = 2}]]],
	["PERK", "BRUISER", "RIVAL PLAY: THEIR PLAYER -40 STAMINA", [[OUT, {}, {left = -480}], [IN, {}, {left = -480}], [OUT, {fresh = true}, {}]]],
	["PERK", "STUBBORN", "USED LAST DRIVE: RIVAL WINDOW -3 YARDS", [[SHORT, {last_scheme = LEADER}, {window = -3}], [IN, {last_scheme = LEADER}, {window = -3}], [SHORT, {last_scheme = OTHER}, {}]]],
	["PERK", "SHAPESHIFTER", "NOT USED LAST DRIVE: STOPS 2 MORE YARDS", [[SHORT, {last_scheme = OTHER}, {stops = 2}], [SHORT, {}, {stops = 2}], [SHORT, {last_scheme = LEADER}, {}]]],
	["CARD", "GROWS", "EACH USE: +1 YARD EACH USE", [[IN, {uses = 3}, {window = 3}], [IN, {uses = 1}, {window = 1}], [IN, {}, {}]]],
	["CARD", "COPIES", "EACH 2 IN DECK: +1 YARD PER 2 IN DECK", [[IN, {copies = 4}, {window = 2}], [IN, {copies = 3}, {window = 1}], [IN, {copies = 1}, {}]]],
	["CARD", "REPEAT", "SAME PLAY AGAIN: +3 IF JUST PLAYED", [[IN, {plays = [0]}, {window = 3}], [IN, {plays = [1]}, {}], [IN, {}, {}]]],
	["CARD", "SWITCH", "SWITCH: +2 AFTER A PASS", [[IN, {plays = [3]}, {window = 2}], [IN, {plays = [1]}, {}], [IN, {}, {}]]],
	["CARD", "RED ZONE", "RED ZONE: +4 INSIDE THE 20", [[IN, {spot = 80}, {window = 4}], [IN, {spot = 79}, {}]]],
	["CARD", "LAST 2:00", "LAST 2:00: HALF THE CLOCK", [[IN, {clock = 120}, {seconds = -15}], [SHORT, {clock = 9}, {seconds = -12}], [IN, {clock = 121}, {}]]],
	["CARD", "WEAR DOWN", "ALWAYS: NEXT SCHEME STOPS +4", [[IN, {}, {next_stops = 4}]]],
	["CARD", "FRESH LEGS", "ALWAYS: USES NO STAMINA. +8% BIG PLAY", [[IN, {}, {left = 360, big_play = 8}], [IN, {rating = 40}, {left = 480, big_play = 8}]]],
	["CARD UPGRADE", "WINDOW", "ALWAYS: WINDOW +1 YARD", [[OUT, {}, {window = 1}]]],
	["PLAYER", "POWER", "ALWAYS: +2 POWER", [[OUT, {}, {power = 2}]]],
	["PLAYER", "POWER 2", "ALWAYS: +4 POWER", [[OUT, {}, {power = 4}]]],
	["PLAYER", "POWER 3", "ALWAYS: +6 POWER", [[OUT, {}, {power = 6}]]],
	["PLAYER", "POWER 4", "ALWAYS: +8 POWER", [[OUT, {}, {power = 8}]]],
	["PLAYER", "STAMINA", "ALWAYS: +4 STAMINA", [[OUT, {}, {left = 48}], [OUT, {rating = 40}, {left = 48}], [OUT, {rating = 100}, {}]]],
	["PLAYER", "STAMINA 2", "ALWAYS: +8 STAMINA", [[OUT, {}, {left = 96}], [OUT, {rating = 40}, {left = 96}], [OUT, {rating = 100}, {}]]],
	["PLAYER", "STAMINA 3", "ALWAYS: +12 STAMINA", [[OUT, {}, {left = 144}], [OUT, {rating = 40}, {left = 144}], [OUT, {rating = 100}, {}]]],
	["PLAYER", "STAMINA 4", "ALWAYS: +16 STAMINA", [[OUT, {}, {left = 192}], [OUT, {rating = 40}, {left = 192}], [OUT, {rating = 100}, {}]]],
	["PLAYER", "BIG PLAY", "ALWAYS: +2% BIG PLAY", [[OUT, {}, {big_play = 2}]]],
	["PLAYER", "BIG PLAY 2", "ALWAYS: +4% BIG PLAY", [[OUT, {}, {big_play = 4}]]],
	["PLAYER", "BIG PLAY 3", "ALWAYS: +6% BIG PLAY", [[OUT, {}, {big_play = 6}]]],
	["PLAYER", "BIG PLAY 4", "ALWAYS: +8% BIG PLAY", [[OUT, {}, {big_play = 8}]]],
	["DEFENDER", "POWER", "ALWAYS: +2 POWER", [[OUT, {}, {defender = 2}]]],
	["DEFENDER", "POWER 2", "ALWAYS: +4 POWER", [[OUT, {}, {defender = 4}]]],
	["DEFENDER", "POWER 3", "ALWAYS: +6 POWER", [[OUT, {}, {defender = 6}]]],
	["DEFENDER", "POWER 4", "ALWAYS: +8 POWER", [[OUT, {}, {defender = 8}]]],
	["DEFENDER", "STAMINA", "ALWAYS: +4 STAMINA", [[OUT, {}, {led = -12}], [OUT, {rating = 40}, {led = -12}], [OUT, {rating = 100}, {}]]],
	["DEFENDER", "STAMINA 2", "ALWAYS: +8 STAMINA", [[OUT, {}, {led = -24}], [OUT, {rating = 40}, {led = -24}], [OUT, {rating = 100}, {}]]],
	["DEFENDER", "STAMINA 3", "ALWAYS: +12 STAMINA", [[OUT, {}, {led = -36}], [OUT, {rating = 40}, {led = -36}], [OUT, {rating = 100}, {}]]],
	["DEFENDER", "STAMINA 4", "ALWAYS: +16 STAMINA", [[OUT, {}, {led = -48}], [OUT, {rating = 40}, {led = -48}], [OUT, {rating = 100}, {}]]],
	["DEFENDER", "TURNOVER", "RIVAL PLAY: +1% TURNOVER", [[OUT, {}, {turnover = 1}]]],
	["DEFENDER", "TURNOVER 2", "RIVAL PLAY: +2% TURNOVER", [[OUT, {}, {turnover = 2}]]],
	["DEFENDER", "TURNOVER 3", "RIVAL PLAY: +3% TURNOVER", [[OUT, {}, {turnover = 3}]]],
	["DEFENDER", "SCHEME", "ALWAYS: STOPS 1 MORE YARD", [[OUT, {}, {stops = 1}], [OUT, {last_scheme = 1}, {stops = 1}]]],
]

var checks := 0
var wrong := 0


class Fixed:  # an ordinary gain, every time
	func roll() -> float: return 0.99
	func between(low: int, _high: int) -> int: return low
	func gauss(middle: float, _spread: float) -> float: return middle


func same(got, wanted, about: String) -> void:
	checks += 1
	if got != wanted:
		wrong += 1
		print("WRONG %s: %s, not %s" % [about, got, wanted])


## The scheme the tests call for a play: one that neither stops it nor is beaten by it, so nothing is near an end of its bar. Its leader has the item.
static func neutral(family: int) -> int:
	return [OUT, IN, IN, OUT][family]


func give(team: Dictionary, kind: String, name: String, family: int) -> void:
	match kind:
		"HEAD": team.heads.append(name)
		"ASSISTANT": team.assistants.append(name)
		"PERK": (team.defense_perks if Perks.for_defense(kind, name) else team.offense_perks)[family] = name
		"CARD": team.cards[family].effect = name
		"CARD UPGRADE": team.cards[family].upgrades = [name]
		"PLAYER": team.offense_upgrades[family].append(name)
		"DEFENDER": team.defense_upgrades[family].append(name)


## Your average team, with these items. Its first four cards are one of each play.
func team_with(items: Array, family: int, now := {}) -> Dictionary:
	var leader := neutral(family)
	var team := Teams.whole(Teams.make([[""], [""], [""], [""]], [50, 50, 50, 50], [50, 50, 50, 50]))
	team.cards = team.cards.duplicate(true)
	for i in 6:
		team.cards.append({id = 10 + i, family = family if i < now.get("copies", 2) - 1 else (family + 1) % 4, effect = ""})
	team.defense_stamina[leader] = now.get("rating", 50)
	team.offense_stamina[family] = now.get("rating", 50)
	for one in items:
		give(team, one[0], one[1], leader if Perks.for_defense(one[0], one[1]) else family)
	return team


## Every number an item could move, for one play and moment: yours for an offense item, the rival's play for a defense one.
func look(items: Array, defense: bool, family: int, now: Dictionary) -> Dictionary:
	var made := Match.new(team_with(items, family, now), Teams.make_rival("X", "ffffff", true, true, [50, 50, 50, 50]), 1)
	made._teams[1].team.offense = [50, 50, 50, 50]
	made.start_with(Match.YOU)
	made._dice = Fixed.new()
	made.score = now.get("score", [0, 0]).duplicate()
	var side := Match.RIVAL if defense else Match.YOU
	made._new_drive(side, now.get("spot", 50))
	made.down = now.get("down", 1)
	made.clock = now.get("clock", 400)
	var team = made._teams[side]
	if defense:
		team.team.offense_stamina[family] = now.get("theirs", 50)
	var size: int = team.hand.size()
	team.hand = Rules.FAMILIES.map(func(f): return {id = f + 1, family = f, effect = ""}) if defense else made._teams[0].team.cards.slice(0, 4)
	if defense:
		team._cards = {family + 1: Perks.ready("CARD", "FRESH LEGS" if now.get("fresh", false) else "", family)}
	team.plays = now.get("plays", []).duplicate()
	team.uses = {family + 1: now.get("uses", 0)}
	team.offense_left[family] = now.get("left", 960)
	var leader := neutral(family)
	var last: int = now.get("last_scheme", -1)
	made._teams[0].last_scheme = leader if last == LEADER else family if last == OTHER else last
	var schemes: Array = made.schemes()
	made._schemes[1 - side] = schemes[leader].duplicate() if defense else Rules.read_scheme(leader).merged({helpers = [], uses = 0})
	made._schemes[1 - side].stops = Rules.SCHEME_STOP
	var card: Dictionary = made._read_hand(side, false)[family]
	var seen := {hand = size, kick = made.field_goal().percent, low = card.low, high = card.high, range_high = card.range_high, power = card.power,
		seconds = card.seconds, stops = schemes[leader].stops, defender = schemes[leader].power, led = schemes[leader].uses}
	for chance in ["big_play", "turnover", "miss", "loss"]:
		seen[chance] = card[chance]
	var lit := {}
	for effect in card.helpers + ([] if now.has("fresh") else schemes[leader].helpers.filter(func(one): return one.moves in ["stops", "stamina"]) if defense else made.field_goal().helpers):
		lit[effect.name] = true
	seen.lit = lit.keys()
	seen.on = [card.perk_on, card.effect_on, schemes[leader].perk_on]
	seen.push = card.inside.matchup + card.inside.yards
	card.guess = card
	made._run(side, card)
	seen.left = team.offense_left[family]
	same(now.get("left", 960) - seen.left, card.uses, "the cost a card shows is what its play uses")
	made._teams[0].last_scheme = -1
	if not defense:
		seen.next_stops = made.schemes()[(family + 1) % 4].stops
	return seen


func _initialize() -> void:
	var known := []
	for item in ITEMS:
		known.append(item[0] + item[1])
		_check(item[0], item[1], item[2], item[3])
	same(Perks.line("SPECIAL CARD", "CHALLENGE"), "UNDO YOUR LAST PLAY OR MISSED FIELD GOAL", "CHALLENGE's line")
	same(Perks.when("SPECIAL CARD", "CHALLENGE"), "ONCE A GAME", "and when it works: test_special_cards.gd has the rest")
	for kind in Perks.TABLE:
		for name in Perks.TABLE[kind] if kind != Perks.SPECIAL else {}:
			same(kind + name in known, true, "a test for %s %s" % [kind, name])
	same([Perks.names("HEAD").size(), Perks.names("HEAD", true).size(), Perks.TABLE.ASSISTANT.size(), Perks.names("PERK").size(), Perks.names("PERK", true).size(), Perks.TABLE.CARD.size()], [6, 6, 14, 6, 6, 8], "how many of each")
	stacking()
	lights()
	secrets()
	print("ITEMS %d items, %d checks, wrong: %d" % [ITEMS.size(), checks, wrong])
	quit(1 if wrong else 0)


func _check(kind: String, name: String, line: String, cases: Array) -> void:
	var defense: bool = Perks.for_defense(kind, name)
	var about := kind + " " + name
	same("%s: %s" % [Perks.when(kind, name), Perks.line(kind, name)], line, about)
	for one in cases:
		var family: int = one[0]
		var before := look([], defense, family, one[1])
		var after := look([[kind, name]], defense, family, one[1])
		var wanted: Dictionary = one[2].duplicate()
		# yards of window, and the yards the power is worth in an even matchup, move the chances too, as docs/rules/match.md says
		var push: int = wanted.get("window", 0) + Rules.power_yards(wanted.get("power", 0), 0) - Rules.power_yards(wanted.get("defender", 0), 0)
		wanted.erase("window")
		for number in Rules.pushed(_card(family), push):
			if number in ["low", "high", "big_play", "turnover", "miss", "loss"]:
				var by: int = Rules.pushed(_card(family), push)[number] - Rules.pushed(_card(family), 0)[number]
				if by:
					wanted[number] = wanted.get(number, 0) + by
		var moved := {}
		for number in before:
			if before[number] is int and after[number] != before[number] and number != "push":
				moved[number] = after[number] - before[number]
		same(_sorted(moved), _sorted(wanted), "%s, play %d, %s" % [about, family, one[1]])
		if kind in ["HEAD", "ASSISTANT"]:
			same(after.lit, [] if one[2].is_empty() or one[2].has("hand") else [name], "%s lights up only when it helps, play %d, %s" % [about, family, one[1]])
		elif kind == "PERK" and not one[1].has("fresh"):
			same(after.on[2 if defense else 0], not one[2].is_empty(), "%s's tag, %s" % [about, one[1]])
		elif kind == "CARD":
			same(after.on[1], not one[2].is_empty(), "%s's color, %s" % [about, one[1]])


func _card(family: int) -> Dictionary:
	return {family = family, inside = {yards = 0, max_yards = 0, big_play = 0, turnover = 0, miss = 0, loss = 0}}


func _sorted(what: Dictionary) -> Array:
	var keys := what.keys().map(func(key): return str(key))
	keys.sort()
	return keys.map(func(key): return [key, what[key]])


func stacking() -> void:
	var plain := look([], false, DEEP, {})
	var both := look([["HEAD", "PASS HEAVY"], ["HEAD", "MANY PLAYS"], ["PERK", "WILD CARD"], ["ASSISTANT", "TWO-MINUTE DRILL"], ["PLAYER", "POWER"], ["ASSISTANT", "VERTICAL THREAT"], ["CARD UPGRADE", "WINDOW"]], false, DEEP, {})
	same([both.push - plain.push, both.power, both.low, both.high, both.range_high], [6, 60, 15, 32, 32], "yards add up, and stay on the bar")
	both = look([["ASSISTANT", "BALL-SECURITY CLINIC"], ["PERK", "SURE HANDS"], ["ASSISTANT", "BOMBS AWAY"], ["PLAYER", "BIG PLAY"], ["PERK", "SURE HANDS"]], false, SHORT, {})
	same([both.turnover, both.big_play], [1, 7 + 6 + 2], "chances add up, and never go under 1%")
	both = look([["HEAD", "RUN WALL"], ["PERK", "CLOSER"], ["ASSISTANT", "FRONT SEVEN FILM"]], true, OUT, {score = [7, 0]})
	same([both.push, both.low, both.high], [-4, 0, 4], "defense adds up")
	# stamina: everything that changes his rating adds up, and 100 is the most that helps. A saver with nothing left to save stays dim
	for one in [[40, 960 - 12 * (80 - 54), true], [60, 960 - 4 * (100 - 74), true], [96, 960, true], [100, 960, false]]:
		both = look([["PLAYER", "STAMINA"], ["ASSISTANT", "FOURTH-QUARTER CONDITIONING"]], false, IN, {rating = one[0]})
		same([both.left, both.lit], [one[1], ["FOURTH-QUARTER CONDITIONING"] if one[2] and one[0] != 96 else []], "both savers with a rating of %d" % one[0])
	for free in [["PERK", "IRON MAN"], ["CARD", "FRESH LEGS"]]:
		both = look([free, ["ASSISTANT", "FOURTH-QUARTER CONDITIONING"]], false, IN, {rating = 40})
		same([both.left, both.lit], [960, []], "nothing to save with %s" % free[1])
	both = look([["PERK", "BRUISER"], ["HEAD", "WEAR DOWN"]], true, IN, {theirs = 70})
	same(both.left, 960 - 12 * (80 - 10), "BRUISER and WEAR DOWN add up")
	both = look([["PERK", "BRUISER"], ["HEAD", "WEAR DOWN"]], true, IN, {rating = 40, left = 500})
	same(both.left, 0, "to all he has left at most")
	both = look([["DEFENDER", "STAMINA 2"], ["ASSISTANT", "IRON LUNGS"]], true, IN, {})
	same([both.led, both.lit], [3 * (80 - 68), ["IRON LUNGS"]], "a defender's stamina adds up")
	# a defender who leads again is tired and no more: both who like it take 3 yards each off every play
	both = look([["PERK", "STUBBORN"], ["HEAD", "SAME DEFENSE"]], true, IN, {last_scheme = LEADER})
	same([both.stops, both.push, both.lit], [5, -5, ["SAME DEFENSE"]], "STUBBORN and SAME DEFENSE add up")
	both = look([["HEAD", "NEW DEFENSE"], ["PERK", "SHAPESHIFTER"], ["DEFENDER", "SCHEME"], ["DEFENDER", "SCHEME"]], true, IN, {})
	same(both.stops, 5 + 2 + 2 + 2, "stops add up")
	# the card's gold line leaves out what the perk's own line says: [last scheme, a scheme upgrade, a WEAR DOWN's yards, stops, the perk's]
	for one in [[-1, [], 0, 7, 2], [2, [], 0, 5, 0], [-1, ["SCHEME"], 0, 8, 2], [-1, [], 4, 11, 2], [2, ["SCHEME"], 4, 10, 0]]:
		var safety := Teams.whole(Teams.make([[""], [""], [""], [""]], [50, 50, 50, 50], [50, 50, 50, 50]))
		safety.defense_perks[2] = "SHAPESHIFTER"
		safety.defense_upgrades[2] = one[1]
		var drive := Match.new(safety, Teams.rival(0), 1)
		drive._teams[0].last_scheme = one[0]
		drive._teams[0].wear_down = one[2]
		same([drive.schemes()[2].stops, drive.schemes()[2].perk_stops, drive.schemes()[1].perk_stops], [one[3], one[4], 0], "SHAPESHIFTER's own yards with %s" % [one])
	# everything at once, both ways: the bar and the chances still hold
	for defense in [false, true]:
		for family in 4:
			var all := []
			for kind in ["HEAD", "ASSISTANT", "PLAYER", "DEFENDER"]:
				for name in Perks.TABLE[kind]:
					all.append([kind, name])
			all.append(["PERK", "BALL HAWK" if defense else "HOME RUN"])
			for spot in [50, 95]:
				var seen := look(all, defense, family, {spot = spot, down = 4, plays = [family], score = [7, 0]})
				same(seen.low < seen.high and seen.high <= seen.range_high and [seen.big_play, seen.turnover, seen.loss].min() >= (0 if seen.big_play == 100 else 1) and seen.big_play + seen.turnover + seen.miss + seen.loss <= 100, true, "all at once, play %d: %s" % [family, seen])


## Who flashes when a play lands: only the coaches with a part in how it ended.
func lights() -> void:
	for one in [["window", 1, "gain", true], ["window", 1, "incompletion", false], ["big_play", 3, "big_play", true], ["big_play", 3, "gain", false], ["turnover", 2, "turnover", true],
			["turnover", 2, "gain", false], ["turnover", -2, "gain", true], ["turnover", -2, "turnover", false], ["miss", -5, "gain", true], ["miss", -5, "incompletion", false], ["miss", -5, "turnover", false], ["stamina", 4, "turnover", false], ["stamina", 4, "incompletion", true], ["loss", 4, "loss", true], ["loss", 4, "gain", false], ["rival_stamina", -20, "loss", true]]:
		same(Perks.helped({moves = one[0], by = one[1]}, one[2]), one[3], "helped: %s" % str(one))
	var team := team_with([["HEAD", "RUN HEAVY"], ["HEAD", "NEW DEFENSE"], ["ASSISTANT", "OPEN FIELD"], ["ASSISTANT", "AIR SHOW"], ["ASSISTANT", "RUN STUFFERS"], ["ASSISTANT", "TWO-MINUTE DRILL"]], IN)
	var made := Match.new(team, Teams.rival(2), 2)
	made.start_with(Match.YOU)
	made._new_drive(Match.YOU, 30)
	made._teams[0].hand = team.cards.slice(0, 4)
	var said := func(effects: Array): return effects.map(func(e): return "%s %s" % [e.name, Perks.gain(e)])
	same(said.call(made.hand()[OUT].helpers), ["RUN HEAVY +1 YARD", "OPEN FIELD +5% BIG PLAY", "TWO-MINUTE DRILL +8 POWER"], "a run")
	same(said.call(made.hand()[DEEP].helpers), ["AIR SHOW -6% INCOMPLETION", "TWO-MINUTE DRILL +8 POWER"], "a pass")
	same(made.schemes().map(func(s): return said.call(s.helpers)), [["NEW DEFENSE STOPS +2", "RUN STUFFERS +8% LOSS"], ["NEW DEFENSE STOPS +2", "RUN STUFFERS +8% LOSS"], ["NEW DEFENSE STOPS +2"], ["NEW DEFENSE STOPS +2"]], "the schemes")
	made._dice = Fixed.new()
	same(said.call(made.play(2)[0].helpers), ["RUN HEAVY +1 YARD", "TWO-MINUTE DRILL +8 POWER"], "who helped a plain gain")
	# on their plays: a stronger scheme helps only against the play it stops
	for scheme in 4:
		made._new_drive(Match.RIVAL, 30)
		made._teams[1].hand = Rules.FAMILIES.map(func(f): return {id = f + 1, family = f, effect = ""})
		made._teams[0].last_scheme = -1
		made._set_scheme(Match.YOU, made.schemes()[scheme])
		var card: Dictionary = made._read_hand(Match.RIVAL, false)[IN]
		card.guess = card
		same(said.call(made._run(Match.RIVAL, card).helpers), ["NEW DEFENSE STOPS +2"] if scheme == IN else [], "their Inside Run against scheme %d" % scheme)


## Your coaches light up from your own side alone: the rival's scheme and their defenders' power change nothing about them.
func secrets() -> void:
	var team := team_with([["HEAD", "RUN HEAVY"], ["HEAD", "TAKEAWAYS"]] + Perks.TABLE.ASSISTANT.keys().slice(0, 5).map(func(n): return ["ASSISTANT", n]), IN)
	var seen := {}
	for scheme in 4:
		for power in [30, 70]:
			var made := Match.new(team, Teams.make_rival("X", "ffffff", true, true, [power, power, power, power]), 7)
			made.start_with(Match.YOU)
			made._new_drive(Match.YOU, 40)
			made._schemes[1] = Rules.read_scheme(scheme).merged({uses = 30, helpers = [{kind = "HEAD", name = "SECRET", moves = "stops", by = 9}]})
			var hand: Array = made.hand()
			seen[str(hand.map(func(c): return [c.id, c.helpers, c.perk_on, c.effect_on, c.power, c.seconds]))] = true
			var text := str(hand) + str(made.scene()) + str(made.field_goal())
			same("SECRET" in text or "scheme" in text or "against" in text or "inside" in text, false, "nothing names the scheme")
			made._dice = Fixed.new()
			same("SECRET" in str(made.play(hand[0].id)), false, "nor does a finished play")
	same(seen.size(), 1, "lights are the same whatever the rival chose")
	# a rival's own coaches would never be handed over
	var rival := Teams.rival(3)
	rival.team.heads = ["RUN WALL", "TAKEAWAYS"]
	var made := Match.new(team, rival, 3)
	made.start_with(Match.YOU)
	made._new_drive(Match.YOU, 40)
	same("RUN WALL" in str(made.hand()) or "TAKEAWAYS" in str(made.hand()), false, "a rival's coaches stay secret")
