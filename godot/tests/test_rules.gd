extends SceneTree
## Every rule of the match, then random matches.   Godot --headless --path godot --script tests/test_rules.gd [-- matches first_seed]

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
const Ai = preload("res://rules/rival_ai.gd")
const P = Match.Phase

var checks := 0
var wrong := 0


func same(got, wanted, about: String) -> void:
	checks += 1
	if got != wanted:
		wrong += 1
		print("WRONG %s: %s, not %s" % [about, got, wanted])


func read(family: int, effect := "", changes := {}, scheme := {}, perks := {}) -> Dictionary:
	var now := {spot = 40, clock = 400, last_play = -1, uses = 0, copies = 3}
	now.merge(changes, true)
	return Rules.read_card(family, effect, now, changes.get("power", 50), changes.get("against", 50), changes.get("half_bars", 8), scheme, perks)


func numbers(card: Dictionary) -> Array:
	return [card.low, card.high, card.big_play, card.turnover, card.miss, card.loss, card.seconds]


func game(seed_number := 1, perks := true) -> RefCounted:
	return Match.new(Teams.balanced(perks), Teams.rival(seed_number), seed_number)


## A match with your drive just started, and one card for each play in your hand.
func drive(perks := true) -> RefCounted:
	var made := game(3, perks)
	made._teams[1].team.defense = [50, 50, 50, 50]
	made._new_drive(Match.YOU, 25)
	made._teams[0].hand = Rules.FAMILIES.map(func(f): return {id = 100 + f, family = f, effect = ""})
	made._schemes[1] = Rules.read_scheme(Rules.INSIDE_RUN, false, 0)
	return made


## Dice that always give the same thing.
class Fixed:
	var chance: float
	var high: bool
	func _init(roll_: float, high_ := true) -> void:
		chance = roll_
		high = high_
	func roll() -> float: return chance
	func between(a: int, b: int) -> int: return b if high else a
	func gauss(middle: float, _spread: float) -> float: return middle


func card_of(made, family: int) -> Dictionary:
	return made.hand().filter(func(c): return c.family == family)[0]


func _initialize() -> void:
	even_numbers()
	schemes()
	power_and_stamina()
	special_cards()
	perks()
	tries()
	overtime_and_kicks()
	secrets()
	print("RULES %d checks, wrong: %d" % [checks, wrong])
	random_matches()
	quit(1 if wrong else 0)


func even_numbers() -> void:
	same(Rules.FAMILIES.map(func(f): return numbers(read(f))), [[4, 6, 5, 2, 0, 3, 30], [4, 8, 9, 3, 0, 6, 30], [6, 10, 7, 3, 25, 3, 25], [9, 17, 10, 4, 45, 6, 25]], "even matchups")
	for family in 4:
		var play: Dictionary = Rules.PLAYS[family]
		for push in range(-40, 41):
			var card := Rules.pushed(read(family), push)
			same(play.low <= card.low and card.low < card.high and card.high <= play.high, true, "window inside the range")
			same(card.big_play >= 1 and card.turnover >= 1 and card.loss >= 1 and (card.miss >= 1) == (family >= 2), true, "chances")


func schemes() -> void:
	for scheme in 4:
		for play in 4:
			var by := -5 if play == scheme else 4 if play == Rules.OPPOSITES[scheme] else 0
			var rating := "BAD" if by < 0 else "GOOD" if by > 0 else "OK"
			same(Rules.play_rating(play, scheme), rating, "matrix")
			same(numbers(read(play, "", {}, Rules.read_scheme(scheme, false, 0))), numbers(Rules.pushed(read(play), by)), "scheme %d against play %d" % [scheme, play])
	same([Rules.read_scheme(1, true, 0).stops, Rules.read_scheme(1, false, 4).stops], [3, 9], "tired scheme, two WEAR DOWNs")


func power_and_stamina() -> void:
	same([read(0, "", {power = 60}).push, read(0, "", {against = 70}).push, read(0, "", {power = 100, against = 100}).push], [1, -2, 0], "power")
	for bars in [[8, 50], [7, 50], [6, 40], [4, 30], [0, 10]]:
		same(read(0, "", {half_bars = bars[0]}).power, bars[1], "stamina and power")
	var made := drive(false)
	var card := card_of(made, 1)
	made._dice = Fixed.new(0.99)
	made.play(card.id)
	same(made._teams[0].half_bars, [8, 6, 8, 8], "a play costs a bar")
	made._teams[0].half_bars = [4, 4, 4, 4]
	made.play(made.hand().filter(func(c): return c.family == 2)[0].id)
	same(made._teams[0].half_bars, [5, 5, 2, 5], "the others rest half a bar")


func special_cards() -> void:
	var cases := [["GROWS", {uses = 3}, 3], ["GROWS", {}, 0], ["COPIES", {copies = 5}, 2], ["REPEAT", {last_play = 0}, 2], ["REPEAT", {last_play = 1}, 0],
		["SWITCH", {last_play = 3}, 2], ["SWITCH", {last_play = 1}, 0], ["SWITCH", {}, 0], ["RED ZONE", {spot = 80}, 3], ["RED ZONE", {spot = 79}, 0]]
	for one in cases:
		var card := read(0, one[0], one[1])
		same([card.push, card.effect_on], [one[2], one[2] > 0], str(one))
	same([read(0, "LAST 2:00", {clock = 121}).seconds, read(0, "LAST 2:00", {clock = 120}).seconds, read(2, "LAST 2:00", {clock = 9}).seconds], [30, 15, 13], "LAST 2:00")
	for effect in ["FRESH LEGS", "WEAR DOWN"]:
		var made := drive(false)
		made._teams[0].hand[1].effect = effect
		made._dice = Fixed.new(0.99)
		made.play(101)
		same([made._teams[0].half_bars[1], made.schemes()[0].stops], [8, 5] if effect == "FRESH LEGS" else [6, 7], effect)


func perks() -> void:
	for perk in Perks.ROWS:
		same(Perks.line(perk) != "", true, perk)
	var made := drive()
	same(made.hand().map(func(c): return c.perk_on), [true, true, false, true], "perks on 1st down")
	same(card_of(made, 1).big_play, 9 + 5, "HOME RUN")
	same([card_of(made, 3).low, card_of(made, 3).high], [15, 22], "WILD CARD: +2, and +4 from the scheme")
	made._teams[0].plays = [3]
	same([card_of(made, 3).low, card_of(made, 3).perk_on], [13, false], "WILD CARD after a Deep Pass")
	made.down = 4
	same([card_of(made, 2).low, card_of(made, 2).high], [9, 13], "CLUTCH")
	made.down = 1
	made._dice = Fixed.new(0.99)
	made.play(100)
	same(made._teams[0].half_bars[0], 8, "IRON MAN")
	# the defenders', each only against his own play
	made = drive()
	made._new_drive(Match.RIVAL, 60)
	made._teams[1].hand = Rules.FAMILIES.map(func(f): return {id = 200 + f, family = f, effect = ""})
	made.rival.team.offense = [50, 50, 50, 50]
	made._teams[1].team.offense = [50, 50, 50, 50]
	made._schemes[0] = {family = 2, stops = 7, bars = 4}
	var far: Array = made._read_hand(Match.RIVAL, false).map(numbers)
	made.spot = 70
	var near: Array = made._read_hand(Match.RIVAL, false).map(numbers)
	same([near[0][0] - far[0][0], near.slice(1)], [-2, far.slice(1)], "LAST STAND inside your 30, only against Inside Run")
	same(far[3][3], 4 + 3, "BALL HAWK")
	made._dice = Fixed.new(0.99)
	var card: Dictionary = made._read_hand(Match.RIVAL, false)[1]
	card.guess = card
	made._run(Match.RIVAL, card)
	same(made._teams[1].half_bars, [8, 4, 8, 8], "BRUISER")
	made._teams[0].last_scheme = -1
	same(made.schemes().map(func(s): return s.stops), [5, 5, 7, 5], "SHAPESHIFTER on a new scheme")
	made._teams[0].last_scheme = 2
	same(made.schemes().map(func(s): return s.stops), [5, 5, 3, 5], "SHAPESHIFTER on the same scheme")
	same(Teams.rival(9).team.offense_perks + Teams.rival(9).team.defense_perks, ["", "", "", "", "", "", "", ""], "rivals have no perks")


func _touchdown(side := Match.YOU) -> RefCounted:
	var made := drive()
	if side == Match.RIVAL:
		made._new_drive(Match.RIVAL, 99)
	made.spot = 99
	made.to_go = 1
	made._dice = Fixed.new(0.99)
	return made


func tries() -> void:
	var made := _touchdown()
	made.play(100)
	same([made.phase, made.score, made.clock], [P.TRY, [6, 0], 450], "a touchdown is 6")
	var before := made.clock as int
	made.kick_try()
	same([made.phase, made.score, made.kicker, made.clock], [P.KICK, [7, 0], Match.YOU, before], "KICK is always good")
	for good in [true, false]:
		made = _touchdown()
		made.play(100)
		made.go_for_two()
		same([made.phase, made.score, made.spot, made.to_go, made.hand().size()], [P.TWO, [6, 0], 97, 3, 4], "GO FOR 2 shows your hand")
		made._dice = Fixed.new(0.99 if good else 0.0)
		var event: Dictionary = made.play(made.hand()[1].id)[0]
		same([event.good, made.score, made.phase, made.clock, made.kicker], [good, [8 if good else 6, 0], P.KICK, before, Match.YOU], "going for 2")
	made = _touchdown()
	made.play(100)
	made.go_for_two()
	made.kick_try()
	same([made.phase, made.score], [P.KICK, [7, 0]], "KICK INSTEAD, after looking at your plays")
	# the rival
	for one in [[[14, 0], 400, 2, 7], [[8, 0], 100, 2, 8], [[7, 0], 100, 2, 8], [[8, 0], 100, 1, 7], [[8, 0], 300, 2, 7], [[6, 0], 100, 2, 7]]:
		made = _touchdown(Match.RIVAL)
		made.score = one[0].duplicate()
		made.clock = one[1]
		made.half = one[2]
		made.choose_scheme(1)
		same(made.score[1], one[3], "the rival's try, %s" % str(one))
	# time runs out on a touchdown
	for one in [[[0, 0], P.OVER, 6], [[0, 6], P.TRY, 6], [[0, 8], P.TRY, 6], [[0, 9], P.OVER, 6]]:
		made = _touchdown()
		made.score = one[0].duplicate()
		made.clock = 20
		made.half = 2
		made.play(100)
		same([made.phase, made.score[0]], [one[1], one[2]], "a touchdown as time runs out, %s" % str(one))


func overtime_and_kicks() -> void:
	var made := _touchdown()
	made.half = 3
	made.play(100)
	same([made.phase, made.score], [P.OVER, [6, 0]], "no try in overtime")
	made = drive()
	made.half = 2
	made.clock = 20
	made._dice = Fixed.new(0.99)
	made.play(100)
	same([made.phase, made.half, made.score], [P.KICK, 3, [0, 0]], "a tie goes to overtime")
	made.kick()
	same(made.clock, 480, "overtime has no clock")
	made = drive()
	made.clock = 130
	made._dice = Fixed.new(0.99)
	made.play(100)
	same(made.clock, 120, "the clock stops at 2:00")
	for one in [[1, 300, false, false], [4, 300, true, true], [2, 120, false, true], [2, 121, false, false]]:
		made = drive()
		made.spot = 70
		made.down = one[0]
		made.clock = one[1]
		same([made.can_punt(), made.can_field_goal()], [one[2], one[3]], "kicks on down %d at %d" % [one[0], one[1]])
	made.down = 4
	made.spot = 30
	same(made.can_field_goal(), false, "no hopeless field goals")
	same([Ai.field_goal_percent(70), Ai.field_goal_percent(68), Ai.field_goal_percent(93)], [69, 65, 97], "field goal odds")
	made.spot = 70
	made._kicks = Fixed.new(0.5)
	made.kick_field_goal()
	same([made.score, made.phase, made.kicker], [[3, 0], P.KICK, Match.YOU], "a good field goal")


## Nothing a screen is given may differ because of what the rival chose, except the finished numbers on a card.
func secrets() -> void:
	var made := drive()
	made._dice = Fixed.new(0.99)
	same([made.scene().keys().map(func(k): return str(k)), made.hand()[0].has("push")], [["ball", "spot", "down", "to_go", "clock", "half", "score"], false], "what a screen is given")
	var event: Dictionary = made.play(100)[0]
	same(event.keys().filter(func(k): return str(k) in ["matchup", "scheme", "push", "against"]), [], "your play names no scheme")
	made = drive()
	made._dice = Fixed.new(0.0)
	made.score = [0, 7]
	same(made.play(100)[0].end, "fumble", "a turnover")


## Any choice at all, thousands of times: every match ends, and every number stays sensible.
func random_matches() -> void:
	var args := OS.get_cmdline_user_args()
	var count := int(args[0]) if args.size() > 0 else 1500
	var first := int(args[1]) if args.size() > 1 else 0
	var rng := RandomNumberGenerator.new()
	rng.seed = 77 + first
	var seen := {}
	for number in range(first, first + count):
		var made := game(number)
		var steps := 0
		while made.phase != P.OVER and steps < 3000:
			steps += 1
			var before: Array = made.score.duplicate()
			var events := []
			match made.phase:
				P.KICK: events = made.kick()
				P.SCHEME: events = made.choose_scheme(rng.randi_range(0, 3))
				P.TRY:
					if rng.randf() < 0.5: events = made.kick_try()
					else: made.go_for_two()
				_:
					if made.phase == P.TWO and rng.randf() < 0.3: events = made.kick_try()
					elif made.can_field_goal() and rng.randf() < 0.5: events = made.kick_field_goal()
					elif made.can_punt() and rng.randf() < 0.5: events = made.punt()
					else: events = made.play(made.hand()[rng.randi_range(0, 3)].id)
			for event in events:
				seen[event.kind + " " + event.end] = seen.get(event.kind + " " + event.end, 0) + 1
			if made.score[0] < before[0] or made.score[1] < before[1] or made.spot < 1 or made.spot > 100 or made.clock < 0 or made.down > 4 or made.to_go < 1 and made.phase == P.OFFENSE:
				same(made.scene(), "sensible", "match %d" % number)
		if made.phase != P.OVER or made.score[0] == made.score[1]:
			same(made.scene(), "over", "match %d" % number)
	print("RANDOM %d matches all finished; every ending seen: %s" % [count, seen])
