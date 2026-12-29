extends SceneTree
## Every item in the one table: its line, and that it moves exactly the numbers its line says, only when its trigger is
## true, and lights up its coach only then.   Godot --headless --path godot --script tests/test_items.gd

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
enum { IN, OUT, SHORT, DEEP }

## [kind, name, its full line, the cases]. A case is [play, what is going on, what moves]; nothing moving is {}.
## The numbers are written out here again on purpose: a changed table must fail.
const ITEMS := [
	["HEAD", "RUN HEAVY", "RUN: WINDOW +1 YARD", [[IN, {}, {window = 1}], [OUT, {}, {window = 1}], [SHORT, {}, {}], [DEEP, {}, {}]]],
	["HEAD", "PASS HEAVY", "PASS: WINDOW +1 YARD", [[IN, {}, {}], [OUT, {}, {}], [SHORT, {}, {window = 1}], [DEEP, {}, {window = 1}]]],
	["HEAD", "MANY PLAYS", "NEW PLAY: WINDOW +2 YARDS", [[IN, {}, {window = 2}], [IN, {plays = [1, 2]}, {window = 2}], [IN, {plays = [0, 2]}, {}]]],
	["HEAD", "SAME PLAY", "REPEAT: WINDOW +2 YARDS", [[OUT, {plays = [1]}, {window = 2}], [OUT, {plays = [1, 0]}, {}], [OUT, {}, {}]]],
	["HEAD", "4TH DOWN", "4TH DOWN: WINDOW +3 YARDS. FIELD GOALS +5%", [[SHORT, {down = 4}, {window = 3, kick = 5}], [SHORT, {down = 3}, {kick = 5}]]],
	["HEAD", "BIG HAND", "START OF DRIVE: HOLD 4 CARDS, NOT 3", [[IN, {}, {hand = 1}]]],
	["HEAD", "RUN WALL", "RIVAL RUN: WINDOW -1 YARD", [[IN, {}, {window = -1}], [OUT, {}, {window = -1}], [SHORT, {}, {}]]],
	["HEAD", "PASS WALL", "RIVAL PASS: WINDOW -1 YARD", [[SHORT, {}, {window = -1}], [DEEP, {}, {window = -1}], [OUT, {}, {}]]],
	["HEAD", "NEW DEFENSE", "NEW SCHEME: STOPS 2 MORE YARDS", [[IN, {}, {stops = 2}], [IN, {last_scheme = 1}, {stops = 2}], [IN, {last_scheme = 0}, {}]]],
	["HEAD", "SAME DEFENSE", "SAME SCHEME: NEVER TIRED", [[IN, {last_scheme = 0}, {stops = 2}], [IN, {last_scheme = 0, level = "BAD"}, {stops = 3}], [IN, {last_scheme = 0, level = "GOOD"}, {stops = 1}], [IN, {last_scheme = 1}, {}]]],
	["HEAD", "TAKEAWAYS", "RIVAL PLAY: +2% TURNOVER", [[IN, {}, {turnover = 2}], [DEEP, {}, {turnover = 2}]]],
	["HEAD", "WEAR DOWN", "RIVAL PLAY: THEIR PLAYER LOSES HALF A BAR MORE", [[IN, {}, {left = -1}], [DEEP, {}, {left = -1}], [IN, {fresh = true}, {}]]],
	["ASSISTANT", "TWO-MINUTE DRILL", "ALWAYS: OFFENSE PLAYERS +10 POWER", [[IN, {}, {power = 10}], [DEEP, {}, {power = 10}]]],
	["ASSISTANT", "FRONT SEVEN FILM", "ALWAYS: DEFENSE PLAYERS +10 POWER", [[IN, {}, {defender = 10}], [DEEP, {}, {defender = 10}]]],
	["ASSISTANT", "FOURTH-QUARTER CONDITIONING", "ALWAYS: YOUR PLAYER LOSES HALF A BAR LESS", [[IN, {}, {left = 1}], [DEEP, {level = "BAD"}, {left = 1}], [IN, {level = "GOOD"}, {}], [IN, {half_bars = 1}, {}]]],
	["ASSISTANT", "IRON LUNGS", "ALWAYS: TIRED SCHEMES STOP ONLY 1 FEWER YARD", [[IN, {last_scheme = 0}, {stops = 1}], [IN, {last_scheme = 0, level = "BAD"}, {stops = 2}], [IN, {last_scheme = 0, level = "GOOD"}, {}], [IN, {last_scheme = 1}, {}]]],
	["ASSISTANT", "GO-FOR-IT COACH", "4TH DOWN: WINDOW +2 YARDS", [[DEEP, {down = 4}, {window = 2}], [DEEP, {down = 3}, {}]]],
	["ASSISTANT", "GROUND GAME", "RUN: WINDOW +1 YARD", [[IN, {}, {window = 1}], [OUT, {}, {window = 1}], [SHORT, {}, {}]]],
	["ASSISTANT", "BALANCED ATTACK", "SWITCH: WINDOW +1 YARD", [[IN, {plays = [2]}, {window = 1}], [SHORT, {plays = [1]}, {window = 1}], [IN, {plays = [2, 1]}, {}], [IN, {}, {}]]],
	["ASSISTANT", "VERTICAL THREAT", "DEEP PASS: MAX YARDS +3", [[DEEP, {}, {high = 3, range_high = 3}], [SHORT, {}, {}]]],
	["ASSISTANT", "OPEN FIELD", "RUN: +3% BIG PLAY", [[OUT, {}, {big_play = 3}], [SHORT, {}, {}]]],
	["ASSISTANT", "BOMBS AWAY", "PASS: +3% BIG PLAY", [[DEEP, {}, {big_play = 3}], [IN, {}, {}]]],
	["ASSISTANT", "BALL-SECURITY CLINIC", "PASS: -2% TURNOVER", [[SHORT, {}, {turnover = -2}], [DEEP, {}, {turnover = -2}], [OUT, {}, {}]]],
	["ASSISTANT", "AIR SHOW", "PASS: -5% INCOMPLETION", [[SHORT, {}, {miss = -5}], [DEEP, {}, {miss = -5}], [IN, {}, {}]]],
	["ASSISTANT", "RUN STUFFERS", "RIVAL RUN: +4% LOSS", [[IN, {}, {loss = 4}], [DEEP, {}, {}]]],
	["ASSISTANT", "PASS BLANKET", "RIVAL PASS: +5% INCOMPLETION", [[SHORT, {}, {miss = 5}], [IN, {}, {}]]],
	["PERK", "CLUTCH", "4TH DOWN: WINDOW +3 YARDS", [[SHORT, {down = 4}, {window = 3}], [SHORT, {down = 1}, {}]]],
	["PERK", "BROKEN RECORD", "REPEAT: WINDOW +2 YARDS", [[IN, {plays = [2, 0]}, {window = 2}], [IN, {plays = [0, 2]}, {}]]],
	["PERK", "WILD CARD", "NEW PLAY: WINDOW +2 YARDS", [[DEEP, {plays = [0]}, {window = 2}], [DEEP, {plays = [3, 0]}, {}]]],
	["PERK", "IRON MAN", "ALWAYS: NEVER LOSES STAMINA", [[IN, {}, {left = 2}], [IN, {level = "BAD"}, {left = 4}], [IN, {level = "GOOD"}, {left = 1}]]],
	["PERK", "HOME RUN", "ALWAYS: +5% BIG PLAY", [[OUT, {}, {big_play = 5}]]],
	["PERK", "SURE HANDS", "ALWAYS: -2% TURNOVER", [[OUT, {}, {turnover = -2}]]],
	["PERK", "CLOSER", "AHEAD: RIVAL WINDOW -2 YARDS", [[SHORT, {score = [7, 0]}, {window = -2}], [SHORT, {score = [7, 7]}, {}], [SHORT, {score = [0, 3]}, {}]]],
	["PERK", "LAST STAND", "GOAL LINE: RIVAL WINDOW -2 YARDS", [[IN, {spot = 70}, {window = -2}], [IN, {spot = 69}, {}]]],
	["PERK", "BALL HAWK", "RIVAL PLAY: +3% TURNOVER", [[DEEP, {}, {turnover = 3}]]],
	["PERK", "BRUISER", "RIVAL PLAY: THEIR PLAYER LOSES 1 EXTRA STAMINA BAR", [[OUT, {}, {left = -2}], [OUT, {fresh = true}, {}]]],
	["PERK", "STUBBORN", "SAME SCHEME: HIS SCHEME NEVER GETS TIRED", [[SHORT, {last_scheme = 2}, {stops = 2}], [SHORT, {last_scheme = 1}, {}]]],
	["PERK", "SHAPESHIFTER", "NEW SCHEME: HIS SCHEME STOPS 2 MORE YARDS", [[SHORT, {last_scheme = 1}, {stops = 2}], [SHORT, {last_scheme = 2}, {}]]],
	["CARD", "GROWS", "EACH USE: +1 YARD EACH USE", [[IN, {uses = 3}, {window = 3}], [IN, {uses = 1}, {window = 1}], [IN, {}, {}]]],
	["CARD", "COPIES", "EACH 2 IN DECK: +1 YARD PER 2 IN DECK", [[IN, {copies = 4}, {window = 2}], [IN, {copies = 3}, {window = 1}], [IN, {copies = 1}, {}]]],
	["CARD", "REPEAT", "REPEAT: +2 IF JUST PLAYED", [[IN, {plays = [0]}, {window = 2}], [IN, {plays = [1]}, {}], [IN, {}, {}]]],
	["CARD", "SWITCH", "SWITCH: +2 AFTER A PASS", [[IN, {plays = [3]}, {window = 2}], [IN, {plays = [1]}, {}], [IN, {}, {}]]],
	["CARD", "RED ZONE", "RED ZONE: +3 INSIDE THE 20", [[IN, {spot = 80}, {window = 3}], [IN, {spot = 79}, {}]]],
	["CARD", "LAST 2:00", "LAST 2:00: HALF THE CLOCK", [[IN, {clock = 120}, {seconds = -15}], [SHORT, {clock = 9}, {seconds = -12}], [IN, {clock = 121}, {}]]],
	["CARD", "WEAR DOWN", "ALWAYS: NEXT SCHEME STOPS +2", [[IN, {}, {next_stops = 2}]]],
	["CARD", "FRESH LEGS", "ALWAYS: COSTS NO STAMINA", [[IN, {}, {left = 2}], [IN, {level = "BAD"}, {left = 4}]]],
	["CARD UPGRADE", "WINDOW", "ALWAYS: WINDOW +1 YARD", [[OUT, {}, {window = 1}]]],
	["PLAYER", "POWER", "ALWAYS: +10 POWER", [[OUT, {}, {power = 10}]]],
	["PLAYER", "STAMINA", "ALWAYS: LOSES HALF A BAR LESS", [[OUT, {}, {left = 1}], [OUT, {level = "BAD"}, {left = 1}], [OUT, {level = "GOOD"}, {}]]],
	["PLAYER", "BIG PLAY", "ALWAYS: +3% BIG PLAY", [[OUT, {}, {big_play = 3}]]],
	["DEFENDER", "POWER", "ALWAYS: +10 POWER", [[OUT, {}, {defender = 10}]]],
	["DEFENDER", "STAMINA", "ALWAYS: TIRED SCHEME STOPS 1 MORE YARD", [[OUT, {}, {again = -1}], [OUT, {last_scheme = 1}, {again = -1, stops = 1}], [OUT, {last_scheme = 1, level = "BAD"}, {again = -1, stops = 1}], [OUT, {last_scheme = 1, level = "GOOD"}, {}]]],
	["DEFENDER", "TURNOVER", "RIVAL PLAY: +2% TURNOVER", [[OUT, {}, {turnover = 2}]]],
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
	var team := Teams.whole(Teams.make([[""], [""], [""], [""]], [50, 50, 50, 50], [50, 50, 50, 50]))
	team.cards = team.cards.duplicate(true)
	for i in 6:
		team.cards.append({id = 10 + i, family = family if i < now.get("copies", 2) - 1 else (family + 1) % 4, effect = ""})
	team.defense_stamina[family] = now.get("level", "NORMAL")
	team.offense_stamina[family] = now.get("level", "NORMAL")
	for one in items:
		give(team, one[0], one[1], family)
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
	var size: int = team.hand.size()
	team.hand = Rules.FAMILIES.map(func(f): return {id = f + 1, family = f, effect = ""}) if defense else made._teams[0].team.cards.slice(0, 4)
	if defense:
		team._cards = {family + 1: Perks.ready("CARD", "FRESH LEGS" if now.get("fresh", false) else "", family)}
	team.plays = now.get("plays", []).duplicate()
	team.uses = {family + 1: now.get("uses", 0)}
	team.half_bars[family] = now.get("half_bars", 8)
	made._teams[0].last_scheme = now.get("last_scheme", -1)
	var schemes: Array = made.schemes()
	# a scheme that neither stops this play nor is beaten by it, so nothing is near an end of its bar
	var neutral: int = [OUT, IN, IN, OUT][family]
	made._schemes[1 - side] = Rules.read_scheme(neutral, 0, 0).merged({helpers = []})
	var card: Dictionary = made._read_hand(side, false)[family]
	var seen := {hand = size, kick = made.field_goal().percent, low = card.low, high = card.high, range_high = card.range_high, power = card.power,
		seconds = card.seconds, stops = schemes[family].stops, defender = schemes[family].power, again = schemes[family].again}
	for chance in ["big_play", "turnover", "miss", "loss"]:
		seen[chance] = card[chance]
	var lit := {}
	for effect in card.helpers + ([] if now.has("fresh") else schemes[family].helpers if defense else made.field_goal().helpers):
		lit[effect.name] = true
	seen.lit = lit.keys()
	seen.on = [card.perk_on, card.effect_on, schemes[family].perk_on]
	seen.push = card.inside.push
	card.guess = card
	made._run(side, card)
	seen.left = team.half_bars[family]
	same(now.get("half_bars", 8) - seen.left, card.uses, "the cost a card shows is what its play uses")
	made._teams[0].last_scheme = -1
	if not defense:
		seen.next_stops = made.schemes()[(family + 1) % 4].stops
	return seen


func _initialize() -> void:
	var known := []
	for item in ITEMS:
		known.append(item[0] + item[1])
		_check(item[0], item[1], item[2], item[3])
	for kind in Perks.TABLE:
		for name in Perks.TABLE[kind]:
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
		# yards of window, and 10 power for each, move the chances too, as docs/rules/match.md says
		var push: int = wanted.get("window", 0) + wanted.get("power", 0) / 10 - wanted.get("defender", 0) / 10
		wanted.erase("window")
		var tired: int = {GOOD = 1, NORMAL = 2, BAD = 3}[one[1].get("level", "NORMAL")]
		var again: int = {"NEW DEFENSE": 2, "SHAPESHIFTER": 2, "SAME DEFENSE": -tired, "STUBBORN": -tired, "IRON LUNGS": 1 - tired}.get(name, 0)
		if again:  # what using a scheme again costs, whether or not it is tired now
			wanted.again = again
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
	return {family = family, inside = {max_yards = 0, big_play = 0, turnover = 0, miss = 0, loss = 0}}


func _sorted(what: Dictionary) -> Array:
	var keys := what.keys().map(func(key): return str(key))
	keys.sort()
	return keys.map(func(key): return [key, what[key]])


func stacking() -> void:
	var plain := look([], false, DEEP, {})
	var both := look([["HEAD", "PASS HEAVY"], ["HEAD", "MANY PLAYS"], ["PERK", "WILD CARD"], ["ASSISTANT", "TWO-MINUTE DRILL"], ["PLAYER", "POWER"], ["ASSISTANT", "VERTICAL THREAT"], ["CARD UPGRADE", "WINDOW"]], false, DEEP, {})
	same([both.push - plain.push, both.power, both.low, both.high, both.range_high], [8, 70, 17, 25, 25], "yards add up, and stay on the bar")
	both = look([["ASSISTANT", "BALL-SECURITY CLINIC"], ["PERK", "SURE HANDS"], ["ASSISTANT", "BOMBS AWAY"], ["PLAYER", "BIG PLAY"], ["PERK", "SURE HANDS"]], false, SHORT, {})
	same([both.turnover, both.big_play], [1, 7 + 3 + 3], "chances add up, and never go under 1%")
	both = look([["HEAD", "RUN WALL"], ["PERK", "CLOSER"], ["ASSISTANT", "FRONT SEVEN FILM"]], true, OUT, {score = [7, 0]})
	same([both.push, both.low, both.high], [-4, 0, 4], "defense adds up")
	# stamina: savers first, but never under half a bar; then what the defense adds; and a saver with nothing left to save stays dim
	for one in [["GOOD", 7], ["NORMAL", 7], ["BAD", 6]]:
		both = look([["PLAYER", "STAMINA"], ["ASSISTANT", "FOURTH-QUARTER CONDITIONING"]], false, IN, {level = one[0]})
		same([both.left, both.lit], [one[1], ["FOURTH-QUARTER CONDITIONING"] if one[0] == "BAD" else []], "both savers with %s stamina" % one[0])
	for free in [["PERK", "IRON MAN"], ["CARD", "FRESH LEGS"]]:
		both = look([free, ["ASSISTANT", "FOURTH-QUARTER CONDITIONING"]], false, IN, {level = "BAD"})
		same([both.left, both.lit], [8, []], "nothing to save with %s" % free[1])
	both = look([["PERK", "BRUISER"], ["HEAD", "WEAR DOWN"]], true, IN, {})
	same(both.left, 8 - 2 - 2 - 1, "BRUISER and WEAR DOWN add up")
	# a tired scheme: whoever saves it is credited once, and only for what it really saved
	both = look([["HEAD", "SAME DEFENSE"], ["ASSISTANT", "IRON LUNGS"]], true, IN, {last_scheme = IN, level = "BAD"})
	same([both.stops, both.lit], [5, ["SAME DEFENSE"]], "SAME DEFENSE leaves IRON LUNGS nothing to do")
	both = look([["PERK", "STUBBORN"], ["HEAD", "SAME DEFENSE"], ["ASSISTANT", "IRON LUNGS"]], true, IN, {last_scheme = IN})
	same([both.stops, both.lit], [5, []], "STUBBORN leaves them nothing to do")
	both = look([["HEAD", "NEW DEFENSE"], ["PERK", "SHAPESHIFTER"], ["DEFENDER", "SCHEME"], ["DEFENDER", "SCHEME"]], true, IN, {})
	same(both.stops, 5 + 2 + 2 + 2, "stops add up")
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
				same(seen.low < seen.high and seen.high <= seen.range_high and [seen.big_play, seen.turnover, seen.loss].min() >= 1 and seen.big_play + seen.turnover + seen.miss + seen.loss <= 100, true, "all at once, play %d: %s" % [family, seen])


## Who flashes when a play lands: only the coaches with a part in how it ended.
func lights() -> void:
	for one in [["window", 1, "gain", true], ["window", 1, "incompletion", false], ["big_play", 3, "big_play", true], ["big_play", 3, "gain", false], ["turnover", 2, "turnover", true],
			["turnover", 2, "gain", false], ["turnover", -2, "gain", true], ["turnover", -2, "turnover", false], ["miss", -5, "gain", true], ["miss", -5, "incompletion", false], ["miss", -5, "turnover", false], ["half_bars", -1, "turnover", false], ["half_bars", -1, "incompletion", true], ["loss", 4, "loss", true], ["loss", 4, "gain", false], ["rival_half_bars", 1, "loss", true]]:
		same(Perks.helped({moves = one[0], by = one[1]}, one[2]), one[3], "helped: %s" % str(one))
	var team := team_with([["HEAD", "RUN HEAVY"], ["HEAD", "NEW DEFENSE"], ["ASSISTANT", "OPEN FIELD"], ["ASSISTANT", "AIR SHOW"], ["ASSISTANT", "RUN STUFFERS"], ["ASSISTANT", "TWO-MINUTE DRILL"]], IN)
	var made := Match.new(team, Teams.rival(2), 2)
	made.start_with(Match.YOU)
	made._new_drive(Match.YOU, 30)
	made._teams[0].hand = team.cards.slice(0, 4)
	var said := func(effects: Array): return effects.map(func(e): return "%s %s" % [e.name, Perks.gain(e)])
	same(said.call(made.hand()[OUT].helpers), ["RUN HEAVY +1 YARD", "OPEN FIELD +3% BIG PLAY", "TWO-MINUTE DRILL +10 POWER"], "a run")
	same(said.call(made.hand()[DEEP].helpers), ["AIR SHOW -5% INCOMPLETION", "TWO-MINUTE DRILL +10 POWER"], "a pass")
	same(made.schemes().map(func(s): return said.call(s.helpers)), [["NEW DEFENSE STOPS +2", "RUN STUFFERS +4% LOSS"], ["NEW DEFENSE STOPS +2", "RUN STUFFERS +4% LOSS"], ["NEW DEFENSE STOPS +2"], ["NEW DEFENSE STOPS +2"]], "the schemes")
	made._dice = Fixed.new()
	same(said.call(made.play(2)[0].helpers), ["RUN HEAVY +1 YARD", "TWO-MINUTE DRILL +10 POWER"], "who helped a plain gain")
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
			made._schemes[1] = Rules.read_scheme(scheme, 0, 0).merged({helpers = [{kind = "HEAD", name = "SECRET", moves = "stops", by = 9}]})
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
