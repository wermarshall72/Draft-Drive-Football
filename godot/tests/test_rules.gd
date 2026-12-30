extends SceneTree
## Every rule of the match but its items (test_items.gd).   Godot --headless --path godot --script tests/test_rules.gd

const Rules = preload("res://rules/play_rules.gd")
const Dice = preload("res://rules/dice.gd")
const Perks = preload("res://rules/perks.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
const Ai = preload("res://rules/rival_ai.gd")
const Any = preload("res://tests/any_choice.gd")
const P = Match.Phase
const KNOWN_SEED := -1219753715653239934
const KNOWN_ROLLS := [88, 49, 32, 38, 87, 93]

var checks := 0
var wrong := 0


func same(got, wanted, about: String) -> void:
	checks += 1
	if got != wanted:
		wrong += 1
		print("WRONG %s: %s, not %s" % [about, got, wanted])


func read(family: int, changes := {}, scheme := {}) -> Dictionary:
	var who := {power = 50, against = 50, half_bars = 8, scheme = scheme, yards = 0, max_yards = 0, big_play = 0, turnover = 0, miss = 0, loss = 0}
	who.merge(changes, true)
	return Rules.read_card(family, who)


func numbers(card: Dictionary) -> Array:
	return [card.low, card.high, card.big_play, card.turnover, card.miss, card.loss]


func game(seed_number := 1, perks := true) -> RefCounted:
	return with_team(Teams.balanced(perks), seed_number)


func with_team(team: Dictionary, seed_number := 1) -> RefCounted:
	var made := Match.new(team, Teams.rival(seed_number), seed_number)
	made.start_with(Match.YOU)
	return made


## A match with your drive just started, and one card for each play in your hand.
func drive(perks := true, team := {}) -> RefCounted:
	var made := with_team(team if team else Teams.balanced(perks), 3)
	made._teams[1].team.defense = [50, 50, 50, 50]
	made._new_drive(Match.YOU, 25)
	made._teams[0].hand = Rules.FAMILIES.map(func(f): return {id = 100 + f, family = f, effect = ""})
	made._schemes[1] = Rules.read_scheme(Rules.INSIDE_RUN, 0, 0).merged({helpers = []})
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
	perks()
	tries()
	overtime_and_kicks()
	secrets()
	stamina()
	stopped_or_slowed()
	coin_toss()
	challenge()
	hands()
	no_ceilings()
	tired_chances()
	seeds()
	print("RULES %d checks, wrong: %d" % [checks, wrong])
	quit(1 if wrong else 0)


func even_numbers() -> void:
	same(Rules.FAMILIES.map(func(f): return numbers(read(f))), [[4, 6, 5, 2, 0, 3], [4, 8, 9, 3, 0, 6], [6, 10, 7, 3, 25, 3], [9, 17, 10, 4, 45, 6]], "even matchups")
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
			same(numbers(read(play, {}, Rules.read_scheme(scheme, 0, 0))), numbers(Rules.pushed(read(play), by)), "scheme %d against play %d" % [scheme, play])
	same([Rules.read_scheme(1, 2, 0).stops, Rules.read_scheme(1, 0, 4).stops], [3, 9], "tired scheme, two WEAR DOWNs")


func power_and_stamina() -> void:
	same([read(0, {power = 60}).inside.push, read(0, {against = 70}).inside.push, read(0, {power = 100, against = 100}).inside.push], [1, -2, 0], "power")
	for bars in [[8, 50], [7, 50], [6, 30], [5, 30], [4, 10], [2, 0], [0, 0]]:
		same(read(0, {half_bars = bars[0]}).power, bars[1], "stamina and power")
	# each whole bar lost costs 20 power, which is 2 yards. Past 0 the card says 0, and the window still loses every yard
	same(range(8, -1, -1).map(func(half): return read(3, {power = 50, half_bars = half}).inside.push), [0, 0, -2, -2, -4, -4, -6, -6, -8], "2 yards for each whole bar")
	same([40, 50, 60, 130].map(func(power): return read(3, {power = power, half_bars = 0}).power), [0, 0, 0, 50], "never below 0")
	for family in 4:
		var worn := read(family, {power = 40, half_bars = 0})
		same(worn.low >= Rules.PLAYS[family].low and worn.low < worn.high, true, "a very tired, weak player's window is still a window: %d to %d" % [worn.low, worn.high])
	var made := drive(false)
	var card := card_of(made, 1)
	made._dice = Fixed.new(0.99)
	made.play(card.id)
	same(made._teams[0].half_bars, [8, 6, 8, 8], "a play costs a bar")
	made._teams[0].half_bars = [4, 4, 4, 4]
	made.play(made.hand().filter(func(c): return c.family == 2)[0].id)
	same(made._teams[0].half_bars, [5, 5, 2, 5], "the others rest half a bar")


func perks() -> void:
	var made := drive()
	same(made.hand().map(func(c): return c.perk_on), [true, true, false, true], "perks on 1st down")
	same(card_of(made, 1).big_play, 9 + 8, "HOME RUN")
	same([card_of(made, 3).low, card_of(made, 3).high], [15, 22], "WILD CARD: +2, and +4 from the scheme")
	made._teams[0].plays = [3]
	same([card_of(made, 3).low, card_of(made, 3).perk_on], [13, false], "WILD CARD after a Deep Pass")
	made.down = 4
	same([card_of(made, 2).low, card_of(made, 2).high], [10, 14], "CLUTCH")
	made.down = 1
	made._dice = Fixed.new(0.99)
	made.play(100)
	same(made._teams[0].half_bars[0], 8, "IRON MAN")
	# the defenders', each only against his own play
	made = drive()
	made._new_drive(Match.RIVAL, 60)
	made._teams[1].hand = Rules.FAMILIES.map(func(f): return {id = 200 + f, family = f, effect = ""})
	made._teams[1].team.offense = [50, 50, 50, 50]
	made._schemes[0] = {family = 2, stops = 7, bars = 4, helpers = []}
	var far: Array = made._read_hand(Match.RIVAL, false).map(numbers)
	made.spot = 70
	var near: Array = made._read_hand(Match.RIVAL, false).map(numbers)
	same([near[0][0] - far[0][0], near.slice(1)], [-3, far.slice(1)], "LAST STAND inside your 30, only against Inside Run")
	same(far[3][3], 4 + 2, "BALL HAWK")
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
	same([made.scene().keys().map(func(k): return str(k)), made.hand()[0].has("inside")], [["ball", "spot", "down", "to_go", "clock", "half", "score"], false], "what a screen is given")
	var event: Dictionary = made.play(100)[0]
	same(event.keys().filter(func(k): return str(k) in ["matchup", "scheme", "push", "against"]), [], "your play names no scheme")
	made = drive()
	made._dice = Fixed.new(0.0)
	made.score = [0, 7]
	same(made.play(100)[0].end, "fumble", "a turnover")


## Everyone starts with 4 bars; stamina is only how fast they drain.
func stamina() -> void:
	same(range(8, -1, -1).map(func(half): return Rules.tired_power(half)), [0, 0, 20, 20, 40, 40, 60, 60, 80], "power lost")
	var team := Teams.balanced(false)
	team.offense_stamina = ["BAD", "NORMAL", "GOOD", "NORMAL"]
	team.defense_stamina = ["BAD", "NORMAL", "GOOD", "NORMAL"]
	# the same play again and again, then two plays by somebody else
	for one in [[0, [4, 0, 0, 1, 2], [4, 4, 0]], [1, [6, 4, 2, 3, 4], [2, 2, 2]], [2, [7, 6, 5, 6, 7], [1, 1, 1]]]:
		var tiring := drive(false, team)
		tiring._dice = Fixed.new(0.99, false)
		var left := []
		var costs := []
		for step in 5:
			tiring.spot = 20
			tiring.down = 1
			tiring.to_go = 10
			var play: int = one[0] if step < 3 else 3
			tiring._teams[0].hand = Rules.FAMILIES.map(func(f): return {id = 100 + f, family = f, effect = ""})
			if step < 3:
				costs.append(card_of(tiring, play).uses)
			tiring.play(100 + play)
			left.append(tiring._teams[0].half_bars[one[0]])
		same([left, costs], [one[1], one[2]], "%s stamina over five plays" % team.offense_stamina[one[0]])
		tiring._new_drive(Match.YOU, 25)
		same(tiring._teams[0].half_bars, [8, 8, 8, 8], "a drive starts full")
	team.big_play = [-3, 0, 3, 0]
	team.takeaways = [-2, 0, 2, 0]
	var made := drive(false, team)
	same(made.hand().map(func(c): return [c.half_bars, c.uses, c.power]), [[8, 4, 50], [8, 2, 50], [8, 1, 50], [8, 2, 50]], "bars on the cards")
	var plain := drive(false)
	var gap := func(name: String): return Rules.FAMILIES.map(func(f): return made.hand()[f][name] - plain.hand()[f][name])
	same(gap.call("big_play"), [made.hand()[0].big_play - plain.hand()[0].big_play, 0, 3, 0], "big play stat")
	same([plain.hand()[0].big_play, made.hand()[0].big_play], [2, 1], "a chance never goes under 1%")
	for stat in [40, 50, 60]:
		var strong := Teams.balanced(false)
		strong.offense = [stat, 50, 50, 50]
		same(drive(false, strong).hand()[0].power, stat, "power stat")
	for one in [made, plain]:
		one._new_drive(Match.RIVAL, 40)
		one._teams[1].hand = Rules.FAMILIES.map(func(f): return {id = 200 + f, family = f, effect = ""})
		one._schemes[0] = Rules.read_scheme(1, 0, 0).merged({helpers = []})
	var turnovers := [made, plain].map(func(one): return one._read_hand(Match.RIVAL, false).map(func(c): return c.turnover))
	same(range(4).map(func(f): return turnovers[0][f] - turnovers[1][f]), [1 - turnovers[1][0] if turnovers[1][0] < 3 else -2, 0, 2, 0], "takeaways stat, only on his own play")
	for family in 4:
		made._teams[0].last_scheme = family
		same([made.schemes()[family].stops, made.schemes()[(family + 1) % 4].stops], [[2, 3, 4, 3][family], 5], "a scheme used twice")
		same(made.schemes().map(func(s): return s.again), [3, 2, 1, 2], "what using it again costs")
	made._teams[0].team.heads = ["NEW DEFENSE"]
	made._teams[0]._ready_effects()
	same(made.schemes().map(func(s): return s.again), [5, 4, 3, 4], "... with what a new scheme would have added")


## STOPPED! is 3 yards or fewer and no first down; anything more against the right scheme is SLOWED.
func stopped_or_slowed() -> void:
	for one in [[3, 10, "stopped"], [4, 10, "slowed"], [0, 10, "stopped"], [-2, 10, "stopped"], [3, 4, "stopped"], [3, 3, "slowed"], [2, 2, "slowed"], [1, 1, "slowed"], [1, 2, "stopped"], [9, 10, "slowed"]]:
		same(Rules.matchup(0, 0, one[0], one[1]), one[2], "%d yards with %d to go" % [one[0], one[1]])
	same([Rules.matchup(3, 0, 2, 10), Rules.matchup(1, 0, 2, 10)], ["beaten", ""], "the wrong scheme never stops or slows")
	var screen = preload("res://match_screen.gd").new()
	var ended := {kind = "play", side = 1, result = "gain", family = 0, end = "", matchup = "slowed"}
	for one in [[{}, "SLOWED"], [{matchup = "stopped"}, "STOPPED!"], [{matchup = "beaten"}, "BEAT YOU"], [{result = "big_play"}, "BIG PLAY"], [{end = "touchdown"}, "TOUCHDOWN"], [{result = "turnover"}, "TURNOVER!"],
			[{result = "loss"}, "LOSS"], [{result = "loss", family = 2}, "SACK!"], [{result = "incompletion", family = 2}, "INCOMPLETION"]]:
		same(screen._verdict(ended.merged(one[0], true)).label, one[1], "the label for %s" % one[0])
	screen.free()
	# in a real drive, both ways round
	for one in [[4, 10, "slowed"], [3, 10, "stopped"], [3, 2, "slowed"]]:
		var made := drive()
		made._new_drive(Match.RIVAL, 40)
		made._set_scheme(Match.YOU, made.schemes()[0])
		made.to_go = one[1]
		made._teams[1].hand = Rules.FAMILIES.map(func(f): return {id = 200 + f, family = f, effect = ""})
		var card: Dictionary = made._read_hand(Match.RIVAL, false)[0]
		card.guess = card
		card.low = one[0]
		card.high = one[0]
		made._dice = Fixed.new(0.99)
		same(made._snap(Match.RIVAL, card).matchup, one[2], "their %d yards with %d to go" % [one[0], one[1]])


func coin_toss() -> void:
	var seen := {}
	for number in 60:
		for heads in [true, false]:
			var made := Match.new(Teams.balanced(), Teams.rival(number), number)
			same([made.phase, made.hand(), made.can_challenge()], [P.TOSS, [], false], "before the toss")
			var event: Dictionary = made.call_toss(heads)[0]
			same([event.won, event.called], [event.heads == heads, heads], "who wins it")
			seen["won" if event.won else "lost, kicker %d" % made.kicker] = true
			if event.won:
				same(made.phase, P.CHOICE, "the winner chooses")
				made.choose_ball(number % 2 == 0)
				same(made.kicker, Match.RIVAL if number % 2 == 0 else Match.YOU, "RECEIVE or KICK")
			same([made.phase, made.kick_kind], [P.KICK, "kickoff"], "ready to kick off")
	same(seen.size(), 3, "you win it, or the rival picks either")
	for first in [Match.YOU, Match.RIVAL]:
		var made := with_team(Teams.balanced())
		made.start_with(first)
		made.kick()
		same(made.ball, 1 - first, "the other team receives")
		made._new_drive(Match.YOU, 50)
		made.clock = 5
		made._dice = Fixed.new(0.5, false)
		made.play(made.hand()[0].id)
		same([made.half, made.kicker], [2, 1 - first], "and kicks off the second half")


func _state(made) -> Array:
	return [made.scene().merged({clock = 0}, true), made.phase, made.kicker, made.kick_kind, made.hand(), made._schemes, made._teams.map(func(t): return t.remember())]


func challenge() -> void:
	var team := Teams.balanced()
	same([drive().can_challenge(), Teams.whole(team).challenge], [false, false], "no CHALLENGE unless your team has it")
	team.challenge = true
	# [what happens, the die, your spot, down]
	for one in [["gain", 0.99, 40, 2], ["turnover", 0.0, 40, 1], ["touchdown", 0.99, 97, 1], ["downs", 0.05, 40, 4], ["two good", 0.99, 97, 1], ["two missed", 0.0, 97, 1]]:
		for card in 4:
			var made := drive(true, team)
			made.spot = one[2]
			made.to_go = mini(10, 100 - made.spot)
			made.down = one[3]
			made._dice = Fixed.new(one[1], one[1] > 0.5)
			if one[0].begins_with("two"):
				made.score = [6, 0]
				made.phase = P.TWO
				made._teams[0].plays = [1, 1]
			made._teams[0].uses = {100 + card: 2}
			made._teams[0].half_bars = [6, 5, 4, 3]
			var before := _state(made)
			var clock: int = made.clock
			var left: int = made.clock - int(made.play(100 + card)[0].after.clock)
			same(made.can_challenge(), true, "challenge after " + one[0])
			var event: Dictionary = made.challenge()[0]
			same(_state(made), before, "everything goes back after " + one[0])
			same([made.clock, made.can_challenge(), event.kind], [clock - left, false, "challenge"], "but the clock")
			same(event.keys().filter(func(k): return str(k) not in ["kind", "side", "before", "after", "end"]), [], "a challenge tells nothing")
			made._dice = Fixed.new(0.99)
			made.play(100 + card)
			same(made.can_challenge(), false, "once a match")
	# a missed field goal, but not a made one
	for good in [true, false]:
		var made := drive(true, team)
		made.spot = 70
		made.down = 4
		made._kicks = Fixed.new(0.0 if good else 0.99)
		var before := _state(made)
		made.kick_field_goal()
		same(made.can_challenge(), not good, "a field goal")
		if not good:
			made.challenge()
			same(_state(made), before, "a missed field goal never happened")
	# never once you have decided something else
	var after := {
		"punt": func(m): m.down = 4; m.punt(),
		"play": func(m): m.play(m.hand()[0].id); same(m._undo.teams[0].plays.size(), 1, "only the last play"); m._undo = {},
	}
	for name in after:
		var made := drive(true, team)
		made._dice = Fixed.new(0.99)
		made.play(100)
		after[name].call(made)
		same(made.can_challenge(), false, "after " + name)
	var made := drive(true, team)
	made._dice = Fixed.new(0.0)
	made.play(100)
	made.choose_scheme(2)
	same(made.can_challenge(), false, "after choosing a scheme")
	for kick in ["kick_try", "go_for_two"]:
		made = drive(true, team)
		made.spot = 99
		made._dice = Fixed.new(0.99)
		made.play(100)
		made.call(kick)
		same(made.can_challenge(), false, "after " + kick)
	# or once the half is over
	for spot in [40, 99]:
		made = drive(true, team)
		made.spot = spot
		made.clock = 10
		made._dice = Fixed.new(0.99)
		made.play(100)
		same(made.can_challenge(), false, "the half has ended")
	# the next roll is a new one
	made = drive(true, team)
	var rolls := []
	for i in 12:
		made._challenges = 1
		rolls.append(made.play(103)[0].yards)
		made.challenge()
	same(rolls.any(func(yards): return yards != rolls[0]), true, "a new roll: %s" % str(rolls))


## 3 cards, 4 with Big Hand, from a deck of 10 or of 4. A played card is always replaced, and no card is ever in two places.
func hands() -> void:
	for small in [false, true]:
		for big in [false, true]:
			var team := Teams.balanced()
			if small:
				team.cards = [0, 3, 5, 8].map(func(i): return team.cards[i])
			if big:
				team.heads = ["BIG HAND"]
			var made := with_team(team)
			made._new_drive(Match.YOU, 30)
			var size := 4 if big else 3
			var played := {}
			for i in 40:
				var ids: Array = made.hand().map(func(c): return c.id)
				var yours = made._teams[0]
				var all: Array = (yours.hand + yours.draw + yours.discard).map(func(c): return c.id)
				all.sort()
				same([ids.size(), all, made._teams[1].hand_size], [size, team.cards.map(func(c): return c.id), 3], "%d cards from a deck of %d" % [size, team.cards.size()])
				played[ids[i % size]] = true
				yours.use(ids[i % size], 2, 0)
			same(played.size(), team.cards.size(), "every card comes round")


## Chances have no limit but 100% together, and then an incompletion goes first, a loss next, then the smaller of the other two.
func no_ceilings() -> void:
	for one in [[{big_play = 40}, [50, 4, 40, 6]], [{big_play = 60}, [70, 4, 20, 6]], [{big_play = 83}, [93, 4, 0, 3]], [{big_play = 88}, [98, 2, 0, 0]], [{big_play = 90}, [100, 0, 0, 0]],
			[{big_play = 500}, [100, 0, 0, 0]], [{turnover = 80}, [10, 84, 0, 6]], [{turnover = 92}, [4, 96, 0, 0]], [{turnover = 300}, [0, 100, 0, 0]], [{big_play = 50, turnover = 50}, [60, 40, 0, 0]], [{big_play = 50, turnover = 57}, [39, 61, 0, 0]]]:
		var card := read(3, one[0])
		same([card.big_play, card.turnover, card.miss, card.loss], one[1], "Deep Pass with %s" % one[0])
	var made := drive()
	for chance in ["big_play", "turnover"]:  # 100% is every time, whatever the die says
		var card := read(3, {chance: 90 if chance == "big_play" else 200})
		for i in 400:
			made._dice = Fixed.new([0.0, 0.5, 0.9999999][i]) if i < 3 else Dice.new("sure", i)
			same(made._roll(card).result, chance, "100% " + chance)


func tired_chances() -> void:
	same(range(5).map(func(bars): return Rules.left_of(40, bars)), [40, 30, 20, 10, 0], "+40% as he tires")
	same([3, 5, 7].map(func(by): return range(5).map(func(bars): return Rules.left_of(by, bars))), [[3, 2, 2, 1, 0], [5, 4, 3, 1, 0], [7, 5, 4, 2, 0]], "whole percents")
	# big play: his stat, two upgrades, his perk, and a coach, on an Outside Run in an even matchup
	var team := Teams.whole(Teams.balanced(false))
	team.big_play = [0, 3, 0, 0]
	team.offense_upgrades[1] = ["BIG PLAY", "BIG PLAY"]
	team.offense_perks[1] = "HOME RUN"
	team.assistants = ["OPEN FIELD"]
	for half in range(8, -1, -1):
		var lost := (8 - half) / 2
		var made := drive(false, team)
		made._teams[0].half_bars[1] = half
		var plain := drive(false)
		plain._teams[0].half_bars[1] = half
		var card := card_of(made, 1)
		same(card.big_play - card_of(plain, 1).big_play, [20, 15, 10, 5, 0][lost], "+20%% with %d half bars" % half)
		var coach: Array = card.helpers.map(func(one): return one.by)
		same([coach, card.perk_on, card.perk_chance], [[[5], [4], [2], [1], []][lost], lost < 4, [8, 6, 4, 2, 0][lost]], "what the coach and the perk really add, once rounded")
		same("%+d%% BIG PLAY" % card.perk_chance in Perks.line("PERK", "HOME RUN", 0, card.perk_chance), true, "his line says so")
		team.big_play = [0, -3, 0, 0]
		same(card_of(drive_tired(team, half), 1).big_play, maxi(1, card_of(plain, 1).big_play - 3 + [17, 13, 9, 4, 0][lost]), "a minus stat never fades")
		team.big_play = [0, 3, 0, 0]
	# turnovers: the same for a defender whose scheme is tired, on his own play only
	team = Teams.whole(Teams.balanced(false))
	team.takeaways = [2, 2, -2, 0]
	team.heads = ["TAKEAWAYS"]
	team.defense_perks = ["BALL HAWK", "BALL HAWK", "BALL HAWK", "BALL HAWK"]
	team.defense_upgrades = [["TURNOVER"], ["TURNOVER"], ["TURNOVER"], []]
	for saver in [[], ["SAME DEFENSE"], ["IRON LUNGS"]]:
		team.heads = ["TAKEAWAYS"] + (saver if saver != ["IRON LUNGS"] else [])
		team.assistants = saver if saver == ["IRON LUNGS"] else []
		var cut: bool = saver == []  # either coach keeps a repeated scheme fresh
		for family in 4:
			var extra: int = [6, 6, 4, 3][family]
			var left: int = (extra + 1) / 2 if cut else extra
			var stat: int = -2 if family == 2 else 0
			var seen := []
			for last in [-1, family]:
				var made := drive(false, team)
				made._new_drive(Match.RIVAL, 40)
				made._teams[0].last_scheme = last
				made._teams[1].hand = Rules.FAMILIES.map(func(f): return {id = 200 + f, family = f, effect = ""})
				var scheme: Dictionary = made.schemes()[family]
				same([scheme.turnover, scheme.again_turnover], [(extra if last < 0 else left) + stat, extra - left], "the scheme's own card, %s" % [saver])
				var coach: Array = scheme.helpers.filter(func(one): return one.name == "TAKEAWAYS").map(func(one): return one.by)
				var before: int = extra - 1
				var part: int = 1 if last < 0 or not cut else left - (before + 1) / 2
				same(coach, [part] if part else [], "the coach on it")
				made._set_scheme(Match.YOU, scheme)
				var cards: Array = made._read_hand(Match.RIVAL, false)
				same(cards[family].helpers.filter(func(one): return one.name == "TAKEAWAYS").map(func(one): return one.by), coach, "and the coach on their play")
				same(scheme.perk_chance, cards[family].your_perk_chance, "the perk too")
				seen.append(cards.map(func(c): return c.inside.turnover))
			for other in 4:
				same(seen[0][other] - seen[1][other], extra - left if other == family else 0, "only his own play, scheme %d play %d" % [family, other])


func drive_tired(team: Dictionary, half: int) -> RefCounted:
	var made := drive(false, team)
	made._teams[0].half_bars[1] = half
	return made


func seeds() -> void:
	# known answers, so a change to our function or to Godot's dice can't go unseen
	same([Dice.number_from(""), Dice.number_from("a"), Dice.number_from("plays-1")], [-3750763034362895579, -5808556873153909620, KNOWN_SEED], "text to number")
	var dice := Dice.new("plays", 1)
	same(range(6).map(func(_i): return dice.between(1, 100)), KNOWN_ROLLS, "the first rolls of a stream")
	var both := []
	for i in 2:
		var made := Match.new(Teams.random(Dice.new("team", 4)), Teams.rival(4), 4)
		var rng := Dice.new("choices", 4)
		var log := []
		while made.phase != P.OVER:
			log += Any.choose(made, rng)
		both.append(log)
	same([str(both[0]) == str(both[1]), both[0].size() > 30], [true, true], "the same seed gives the same match, %d events" % both[0].size())
