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
	var who := {power = 50, against = 50, full_power = 50, stamina = 100, scheme = scheme, yards = 0, max_yards = 0, big_play = 0, turnover = 0, miss = 0, loss = 0}
	who.merge(changes, true)
	return Rules.read_card(family, who)


## A scheme already called, as a match keeps it.
func called(scheme: int, more := 0) -> Dictionary:
	return Rules.read_scheme(scheme, more).merged({helpers = [], uses = 30})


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
	made._schemes[1] = called(Rules.INSIDE_RUN)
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
	defenders_stamina()
	tiring_plays()
	one_leader()
	bonuses_show()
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
			same(numbers(read(play, {}, Rules.read_scheme(scheme))), numbers(Rules.pushed(read(play), by)), "scheme %d against play %d" % [scheme, play])
	same([Rules.read_scheme(1).stops, Rules.read_scheme(1, 4).stops], [5, 9], "a WEAR DOWN")


func power_and_stamina() -> void:
	same([read(0, {power = 60}).inside.matchup, read(0, {against = 70}).inside.matchup, read(0, {power = 100, against = 100}).inside.matchup], [1, -2, 0], "power")
	# in parts of 960: 2 bars of 240 at 40, and 12 less for each point up to 70, then 4 less for each up to 100
	var ratings := [0, 30, 40, 44, 50, 60, 69, 70, 71, 80, 90, 99, 100, 101, 130, -40, Rules.NEVER]
	var costs := [960, 600, 480, 432, 360, 240, 132, 120, 116, 80, 40, 4, 0, 0, 0, 1440, 0]
	same(ratings.map(Rules.play_cost), costs, "what one play costs on offense")
	same(ratings.map(Rules.lead_cost), costs.map(func(cost): return cost / 4), "and a quarter of that leading a scheme")
	same(range(-20, 100).all(func(rating): return Rules.lead_cost(rating) > Rules.lead_cost(rating + 1) and Rules.play_cost(rating) == 4 * Rules.lead_cost(rating)), true, "every point up to 100 helps, on both sides")
	same([480, 360, 240, 120, 120, 90, 60, 30, 960, 0, 1].map(Rules.percent), [50, 38, 25, 13, 13, 9, 6, 3, 100, 0, 1], "as a screen says them")
	same([Rules.rating_words(60), Rules.rating_words(Rules.NEVER)], ["60", "MAX"], "how a rating is said")
	# 20 power for each bar lost, and in between for less
	same([960, 948, 912, 864, 768, 720, 672, 480, 240, 48, 0].map(Rules.tired_power), [0, 1, 4, 8, 16, 20, 24, 40, 60, 76, 80], "power lost")
	same(range(960).all(func(left): return Rules.tired_power(left) in [Rules.tired_power(left + 1), Rules.tired_power(left + 1) + 1]), true, "smoothly")
	same([40, 0, -30].map(func(power): return read(3, {power = power}).power), [40, 0, 0], "never shown below 0")
	same([read(3, {power = -30}).inside.matchup, read(3, {power = 0}).inside.matchup], [-8, -5], "but the window still loses every yard")
	for family in 4:
		var worn := read(family, {power = -40})
		same(worn.low >= Rules.PLAYS[family].low and worn.low < worn.high, true, "a very tired, weak player's window is still a window: %d to %d" % [worn.low, worn.high])
	var made := drive(false)
	made._dice = Fixed.new(0.99)
	made.play(card_of(made, 1).id)
	same(made._teams[0].offense_left, [960, 600, 960, 960], "a play costs a bar and a half")
	made._teams[0].offense_left = [480, 480, 480, 864]
	made.play(made.hand().filter(func(c): return c.family == 2)[0].id)
	same(made._teams[0].offense_left, [600, 600, 120, 960], "the others get half a bar back, and never more than they had")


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
	same(made._teams[0].offense_left[0], 960, "IRON MAN")
	# the defenders': whoever leads the scheme, on every play, and nobody else
	made = drive()
	made._new_drive(Match.RIVAL, 60)
	made._teams[1].hand = Rules.FAMILIES.map(func(f): return {id = 200 + f, family = f, effect = ""})
	made._teams[1].team.offense = [50, 50, 50, 50]
	var read_for := func(leader: int, spot: int): made.spot = spot; made._schemes[0] = called(leader); return made._read_hand(Match.RIVAL, false)
	for leader in 4:
		var far: Array = read_for.call(leader, 60).map(func(c): return c.low)
		var near: Array = read_for.call(leader, 70).map(func(c): return c.low)
		same(range(4).map(func(f): return near[f] - far[f]), [0, -3, -3, -3] if leader == 0 else [0, 0, 0, 0], "LAST STAND inside your 30, when the D-line leads (their Inside Run is already at the end of its bar)")
	same(range(4).map(func(leader): return read_for.call(leader, 60).map(func(c): return c.inside.turnover)), [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [2, 2, 2, 2]], "BALL HAWK, on every play the CB leads")
	same(read_for.call(1, 60).map(func(c): return c.uses), [840, 840, 840, 840], "BRUISER, on every play")
	same(read_for.call(3, 60).map(func(c): return c.uses), [360, 360, 360, 360], "... and only when he leads")
	made._teams[0].last_scheme = -1
	same(made.schemes().map(func(s): return s.stops), [5, 5, 7, 5], "SHAPESHIFTER on a new scheme")
	made._teams[0].last_scheme = 2
	same(made.schemes().map(func(s): return s.stops), [5, 5, 5, 5], "SHAPESHIFTER on the same scheme")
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
	same(event.keys().filter(func(k): return str(k) in ["matchup", "scheme", "push", "against", "your_leader", "leader_uses"]), [], "your play names no scheme")
	made = drive()
	made._dice = Fixed.new(0.0)
	made.score = [0, 7]
	same(made.play(100)[0].end, "fumble", "a turnover")


## The offense: a use, a rest, a new drive, and the half.
func stamina() -> void:
	var team := Teams.balanced(false)
	team.offense_stamina = [40, 50, 60, 70]
	# the same play three times, then two by somebody else
	for one in [[0, [480, 0, 0, 120, 240], [480, 480, 0]], [1, [600, 240, 0, 120, 240], [360, 360, 240]], [2, [720, 480, 240, 360, 480], [240, 240, 240]]]:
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
			left.append(tiring._teams[0].offense_left[one[0]])
		same([left, costs], [one[1], one[2]], "a rating of %d over five plays" % team.offense_stamina[one[0]])
		tiring._teams[0].offense_left = [0, 288, 768, 960]
		tiring._new_drive(Match.RIVAL, 25)
		same(tiring._teams[0].offense_left, [0, 288, 768, 960], "nothing comes back on the other side's drive")
		tiring._new_drive(Match.YOU, 25)
		same(tiring._teams[0].offense_left, [240, 528, 960, 960], "a bar back between drives")
	team.big_play = [-3, 0, 3, 0]
	var made := drive(false, team)
	same(made.hand().map(func(c): return [c.stamina, c.uses, c.power]), [[960, 480, 50], [960, 360, 50], [960, 240, 50], [960, 120, 50]], "on the cards")
	made._teams[0].offense_left = [720, 864, 96, 960]
	same(made.hand().map(func(c): return [c.stamina, c.uses, c.power, c.full_power]), [[720, 480, 30, 50], [864, 360, 42, 50], [96, 96, 0, 50], [960, 120, 50, 50]], "tired")
	made._teams[0].offense_left = Match.Team.RESTED.duplicate()
	var plain := drive(false)
	same([plain.hand()[0].big_play, made.hand()[0].big_play], [2, 1], "a chance never goes under 1%")
	same(made.hand()[2].big_play - plain.hand()[2].big_play, 3, "big play stat")
	for stat in [40, 50, 60]:
		var strong := Teams.balanced(false)
		strong.offense = [stat, 50, 50, 50]
		same(drive(false, strong).hand()[0].power, stat, "power stat")


## The defense: whoever leads a drive pays for each play of it, and his power drops with that. Everyone else rests.
func defenders_stamina() -> void:
	var team := Teams.balanced(false)
	team.defense_stamina = [40, 50, 60, 70]
	var made := drive(false, team)
	same(made.schemes().map(func(s): return [s.stamina, s.uses, s.power, s.same]), [[960, 120, 50, false], [960, 90, 50, false], [960, 60, 50, false], [960, 30, 50, false]], "before anyone led")
	var seen := []
	for leader in [0, 0, 1, 0]:
		made._new_drive(Match.RIVAL, 40)
		made._set_scheme(Match.YOU, made.schemes()[leader])
		made._teams[1].hand = Rules.FAMILIES.map(func(f): return {id = 200 + f, family = f, effect = ""})
		made._dice = Fixed.new(0.99, false)
		var left: int = made._teams[0].defense_left[leader]
		for play in 3:
			var card: Dictionary = made._read_hand(Match.RIVAL, false)[2]
			card.guess = card
			same(card.inside.against, 50 - Rules.tired_power(left), "his power now")
			var event: Dictionary = made._run(Match.RIVAL, card)
			var was := left
			left -= [120, 90][leader]
			same([made._teams[0].defense_left[leader], event.your_leader.map(func(one): return one.stamina)], [left, [was, left]], "he pays for each play")
			same(event.your_leader.map(func(one): return [one.power, one.full_power]), [was, left].map(func(one): return [maxi(0, 50 - Rules.tired_power(one)), 50]), "and a screen can say so")
			same(made._read_scheme(0, leader, false).stops, 5, "his scheme stops as much as ever")
		made._new_drive(Match.YOU, 25)
		seen.append(made._teams[0].defense_left.duplicate())
	same(seen, [[600, 960, 960, 960], [240, 960, 960, 960], [480, 690, 960, 960], [120, 930, 960, 960]], "the leader pays, and the others get a bar back")
	same(made.schemes().map(func(s): return [s.stamina, s.uses, s.power, s.full_power]), [[120, 120, 0, 50], [930, 90, 47, 50], [960, 60, 50, 50], [960, 30, 50, 50]], "tired defenders on their schemes")
	made._new_drive(Match.YOU, 25)
	same(made._teams[0].defense_left, [120, 930, 960, 960], "nobody rests while you have the ball")
	# the half: whoever is on the field, everyone is full, and that drive costs nobody
	for half in [1, 2]:
		for side in [Match.YOU, Match.RIVAL]:
			made = drive(false, team)
			made._new_drive(side, 40)
			if side == Match.RIVAL:
				made._set_scheme(Match.YOU, made.schemes()[1])
			made.half = half
			for one in made._teams:
				one.offense_left = [100, 200, 300, 400]
				one.defense_left = [100, 200, 300, 400]
			made.clock = 5
			made._dice = Fixed.new(0.99, false)
			var card: Dictionary = made._read_hand(side, false)[0]
			card.guess = card
			made._snap(side, card)
			same([made.half, made._teams.all(func(one): return one.offense_left == [960, 960, 960, 960] and one.defense_left == [960, 960, 960, 960])], [half + 1, true], "everyone is full after half %d" % half)
			made.kick()
			same(made._teams.all(func(one): return one.offense_left == [960, 960, 960, 960] and one.defense_left == [960, 960, 960, 960]), true, "and stays so for the kickoff")


## Which plays tire the leader, on either defense: every snap and a 2-point try, and never a kick or a punt.
func tiring_plays() -> void:
	for defense in 2:
		for rating in [0, 40, 50, 60, 70, 88, 100]:
			var team := Teams.whole(Teams.balanced(false)).duplicate(true)
			var made := with_team(team, 3)
			for one in made._teams:
				one.team = Teams.whole(one.team).duplicate(true)
				one.team.defense_stamina = [rating, rating, rating, rating]
				one.team.assistants = []
				one.team.heads = []
				one.team.defense_perks = ["", "", "", ""]
				one._ready_effects()
			made._new_drive(1 - defense, 30)
			made._set_scheme(defense, made._read_schemes(defense)[2])
			made._dice = Fixed.new(0.99, false)
			var left := 960
			var snap := func(kind: String) -> void:
				var card: Dictionary = made._read_card(1 - defense, made._teams[1 - defense].hand[0], false)
				card.guess = card
				if kind == "two":
					made._two(1 - defense, card)
				else:
					made._run(1 - defense, card)
			for play in 14:  # a long drive: down to nothing, and never past it
				snap.call("snap")
				left = maxi(0, left - Rules.lead_cost(rating))
				same(made._teams[defense].defense_left, [960, 960, left, 960], "play %d of a long drive, rated %d, team %d" % [play + 1, rating, defense])
			same(left == 960, rating == 100, "only 100 never tires")
			made._teams[defense].defense_left = [300, 300, 480, 300]
			made._field_goal(1 - defense)
			same(made._teams[defense].defense_left[2] in [480, 960], true, "a field goal tires nobody")
			made._new_drive(1 - defense, 30)
			made._set_scheme(defense, made._read_schemes(defense)[2])
			made._teams[defense].defense_left = [300, 300, 480, 300]
			made._punt(1 - defense)
			same(made._teams[defense].defense_left, [540, 540, 480, 540], "nor does a punt: the drive is over, and the other three get a bar back")
			made._new_drive(1 - defense, 97)
			made._set_scheme(defense, made._read_schemes(defense)[2])
			made._teams[defense].defense_left = [300, 300, 480, 300]
			snap.call("two")
			same(made._teams[defense].defense_left, [300, 300, 480 - mini(480, Rules.lead_cost(rating)), 300], "a 2-point try does")


## Whoever leads the scheme faces every play: his power, stamina, perk, takeaways, and upgrades. The other three do nothing.
func one_leader() -> void:
	for side in [Match.YOU, Match.RIVAL]:
		for leader in 4:
			var team := Teams.whole(Teams.balanced(false)).duplicate(true)
			var made := drive(false, team)
			made._new_drive(1 - side, 40)
			made._teams[1 - side].hand = Rules.FAMILIES.map(func(f): return {id = 200 + f, family = f, effect = ""})
			made._teams[1 - side].team.offense = [50, 50, 50, 50]
			var defense = made._teams[side]
			defense.team = Teams.whole(defense.team).duplicate(true)
			defense.team.defense = [50, 50, 50, 50]
			defense._ready_effects()
			made._schemes[side] = called(leader)
			defense.rest()
			var cards := func(): return made._read_hand(1 - side, false).map(numbers)
			var even: Array = cards.call()
			same(even, Rules.FAMILIES.map(func(play): return numbers(read(play, {}, Rules.read_scheme(leader)))), "the matrix, with even power")
			for other in 4:
				defense.team.defense[other] = 80
				defense.defense_left[other] = 864
				defense.team.takeaways[other] = 3
				defense.team.defense_upgrades[other] = ["POWER", "TURNOVER 3"]
				defense.team.defense_perks[other] = "BALL HAWK"
				defense._ready_effects()
				var now: Array = cards.call()
				same(now == even, other != leader, "defender %d, with scheme %d" % [other, leader])
				if other == leader:
					same(made._read_hand(1 - side, false).map(func(c): return c.inside.against), [74, 74, 74, 74], "his power, tired: 80 + 2 - 8")
					same(made._read_hand(1 - side, false).map(func(c): return c.inside.turnover), [7, 7, 7, 7], "his takeaways, perk, and upgrade, at 90%: 3 + 2 + 3")
				defense.team.defense[other] = 50
				defense.defense_left[other] = 960
				defense.team.takeaways[other] = 0
				defense.team.defense_upgrades[other] = []
				defense.team.defense_perks[other] = ""
				defense._ready_effects()
	# coaches still work for the whole team
	for leader in 4:
		var team := Teams.whole(Teams.balanced(false)).duplicate(true)
		team.heads = ["RUN HEAVY", "TAKEAWAYS"]
		var made := drive(false, team)
		made._new_drive(Match.RIVAL, 40)
		made._set_scheme(Match.YOU, made.schemes()[leader])
		same(made._read_hand(Match.RIVAL, false).all(func(c): return c.inside.turnover == 1), true, "TAKEAWAYS, whoever leads")


## A bonus always moves the window, however far down the matchup has pushed it, unless the window is at that end of its bar.
func bonuses_show() -> void:
	for family in 4:
		var play: Dictionary = Rules.PLAYS[family]
		for matchup in range(-40, 41):
			var plain := Rules.pushed(read(family), matchup)
			for yards in [-3, -2, -1, 1, 2, 3, 4]:
				var moved := Rules.pushed(read(family, {yards = yards}), matchup)
				same(play.low <= moved.low and moved.low < moved.high and moved.high <= play.high, true, "still on its bar")
				var stuck: bool = plain.high == play.high if yards > 0 else plain.low == play.low
				same([plain.low, plain.high] != [moved.low, moved.high] or stuck, true, "play %d, matchup %d, bonus %d: %s, then %s" % [family, matchup, yards, [plain.low, plain.high], [moved.low, moved.high]])
	# the one from the playtest: BROKEN RECORD, after an Inside Run that the rival's scheme stops and that left him tired
	var team := Teams.whole(Teams.balanced(false)).duplicate(true)
	var record := team.duplicate(true)
	record.offense_perks[0] = "BROKEN RECORD"
	for against in [30, 50, 70, 90]:
		for scheme in 4:
			var hands := []
			for one in [team, record]:
				var made := drive(false, one.duplicate(true))
				made._teams[1].team.defense = [against, against, against, against]
				made._schemes[1] = called(scheme)
				made._teams[0].hand = range(3).map(func(i): return {id = 100 + i, family = 0, effect = ""})
				made._teams[0].draw = [{id = 110, family = 0, effect = ""}]
				made._dice = Fixed.new(0.99, false)
				same(made.hand().all(func(c): return not c.perk_on), true, "not before the first one")
				made.play(101)
				same(made.hand().size(), 3, "three Inside Runs")
				hands.append(made.hand())
			for at in 3:
				var was: Dictionary = hands[0][at]
				var now: Dictionary = hands[1][at]
				same([now.perk_on, now.high > was.high and now.low >= was.low or was.high == was.range_high], [true, true], "scheme %d, power %d: %d to %d, then %d to %d" % [scheme, against, was.low, was.high, now.low, now.high])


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


## Everything a Challenge puts back: all but the clock and your piles of cards.
func _state(made) -> Array:
	var teams: Array = made._teams.map(func(t): return t.remember())
	for pile in ["hand", "draw", "discard", "uses"]:
		teams[0].erase(pile)
	return [made.scene().merged({clock = 0}, true), made.phase, made.kicker, made.kick_kind, made._schemes, teams]


## drive(), with a Challenge (card 50) beside the four plays in your hand. It comes from no deck, as they do.
func drive_with_one() -> RefCounted:
	var team := Teams.balanced()
	team.cards.append(Teams.special("CHALLENGE", 50))
	var made := drive(true, team)
	made._teams[0].draw = made._teams[0].draw.filter(func(card): return card.id != 50)
	made._teams[0].hand.append(Teams.special("CHALLENGE", 50))
	return made


func challenge() -> void:
	same([drive().can_challenge(), drive().may("play", [50])], [false, false], "no Challenge unless it is in your deck")
	same([drive_with_one().can_challenge(), drive_with_one().may("play", [50])], [false, false], "nothing to undo on the first play")
	# [what happens, the die, your spot, down]
	for one in [["gain", 0.99, 40, 2], ["turnover", 0.0, 40, 1], ["touchdown", 0.99, 97, 1], ["downs", 0.05, 40, 4], ["two good", 0.99, 97, 1], ["two missed", 0.0, 97, 1]]:
		for card in 4:
			var made := drive_with_one()
			made.spot = one[2]
			made.to_go = mini(10, 100 - made.spot)
			made.down = one[3]
			made._dice = Fixed.new(one[1], one[1] > 0.5)
			if one[0].begins_with("two"):
				made.score = [6, 0]
				made.phase = P.TWO
				made._teams[0].plays = [1, 1]
			made._teams[0].uses = {100 + card: 2}
			made._teams[0].offense_left = [768, 624, 480, 336]
			made._teams[1].defense_left = [700, 640, 500, 300]
			var before := _state(made)
			var piles: Array = [made._teams[0].hand.duplicate(), made._teams[0].draw.duplicate()]
			var clock: int = made.clock
			var left: int = made.clock - int(made.play(100 + card)[0].after.clock)
			same([made.can_challenge(), made.may("play", [50]), made.ready_specials().map(func(c): return c.id)], [true, true, [50]], "challenge after " + one[0])
			if one[0] in ["gain", "two missed"]:
				same([made._teams[0].offense_left[card] < [768, 624, 480, 336][card], made._teams[1].defense_left[0] < 700], [card != 0, true], "the play tired both sides, but never an IRON MAN")
			var event: Dictionary = made.play(50)[0]
			same(_state(made), before, "everything goes back after " + one[0])
			var yours = made._teams[0]
			same([yours.hand, yours.draw, yours.discard.map(func(c): return c.id), yours.uses], [piles[0].slice(0, 4) + [piles[1][-1]], piles[1].slice(0, -1), [50], {100 + card: 2, 50: 1}], "the play is in your hand again, and another card takes the Challenge's spot")
			same([made.clock, made.can_challenge(), event.kind], [clock - left, false, "challenge"], "but the clock")
			same(event.keys().filter(func(k): return str(k) not in ["kind", "side", "before", "after", "end"]), [], "a challenge tells nothing")
			made._dice = Fixed.new(0.99)
			made.play(100 + card)
			same([made.can_challenge(), made.may("play", [50]), made._undo], [false, false, {}], "once a match")
	# a missed field goal, but not a made one
	for good in [true, false]:
		var made := drive_with_one()
		made.spot = 70
		made.down = 4
		made._kicks = Fixed.new(0.0 if good else 0.99)
		var before := _state(made)
		made.kick_field_goal()
		same(made.can_challenge(), not good, "a field goal")
		if not good:
			same(made.ready_specials()[0].undoes, {kind = "field_goal", end = "missed_field_goal"}, "what it would undo")
			made.play(50)
			same(_state(made), before, "a missed field goal never happened")
	# never once you have decided something else
	var after := {
		"punt": func(m): m.down = 4; m.punt(),
		"play": func(m): m.play(101); same(m._undo.teams[0].plays.size(), 1, "only the last play"); m._undo = {},
	}
	for name in after:
		var made := drive_with_one()
		made._dice = Fixed.new(0.99)
		made.play(100)
		after[name].call(made)
		same(made.can_challenge(), false, "after " + name)
	var made := drive_with_one()
	made._dice = Fixed.new(0.0)
	made.play(100)
	made.choose_scheme(2)
	same(made.can_challenge(), false, "after choosing a scheme")
	for kick in ["kick_try", "go_for_two"]:
		made = drive_with_one()
		made.spot = 99
		made._dice = Fixed.new(0.99)
		made.play(100)
		made.call(kick)
		same(made.can_challenge(), false, "after " + kick)
	# or once the half is over
	for spot in [40, 99]:
		made = drive_with_one()
		made.spot = spot
		made.clock = 10
		made._dice = Fixed.new(0.99)
		made.play(100)
		same(made.can_challenge(), false, "the half has ended")
	# the next roll is a new one
	made = drive_with_one()
	var rolls := []
	for i in 12:
		rolls.append(made.play(103)[0].yards)
		made.play(50)
		made._teams[0].uses.erase(50)
		made._teams[0].hand.append(made._teams[0].discard.pop_back())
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
	var percents := [960, 720, 480, 240, 0]
	same(percents.map(func(left): return Rules.left_of(40, left)), [40, 30, 20, 10, 0], "+40% as he tires")
	same([3, 5, 7].map(func(by): return percents.map(func(left): return Rules.left_of(by, left))), [[3, 2, 2, 1, 0], [5, 4, 3, 1, 0], [7, 5, 4, 2, 0]], "whole percents")
	same([912, 864, 672, 144].map(func(left): return Rules.left_of(10, left)), [10, 9, 7, 2], "and in between")
	# big play: his stat, two upgrades, his perk, and a coach, on an Outside Run in an even matchup
	var team := Teams.whole(Teams.balanced(false))
	team.big_play = [0, 3, 0, 0]
	team.offense_upgrades[1] = ["BIG PLAY", "BIG PLAY"]
	team.offense_perks[1] = "HOME RUN"
	team.assistants = ["OPEN FIELD"]
	for lost in 5:
		var left: int = percents[lost]
		var made := drive_tired(team, left)
		var plain := drive_tired(Teams.balanced(false), left)
		var card := card_of(made, 1)
		same(card.big_play - card_of(plain, 1).big_play, [20, 15, 10, 5, 0][lost], "+20%% with %d left" % left)
		var coach: Array = card.helpers.map(func(one): return one.by)
		same([coach, card.perk_on, card.perk_chance], [[[5], [4], [2], [1], []][lost], lost < 4, [8, 6, 4, 2, 0][lost]], "what the coach and the perk really add, once rounded")
		same("%+d%% BIG PLAY" % card.perk_chance in Perks.line("PERK", "HOME RUN", 0, card.perk_chance), true, "his line says so")
		team.big_play = [0, -3, 0, 0]
		same(card_of(drive_tired(team, left), 1).big_play, maxi(1, card_of(plain, 1).big_play - 3 + [17, 13, 9, 4, 0][lost]), "a minus stat never fades")
		team.big_play = [0, 3, 0, 0]
	# turnovers: the same for the defender who leads, on every play. The scheme's card, the coach, and the perk all say what is really left
	team = Teams.whole(Teams.balanced(false))
	team.takeaways = [2, 2, -2, 0]
	team.heads = ["TAKEAWAYS"]
	team.defense_perks = ["BALL HAWK", "BALL HAWK", "BALL HAWK", "BALL HAWK"]
	team.defense_upgrades = [["TURNOVER"], ["TURNOVER"], ["TURNOVER"], []]
	for family in 4:
		for left in [960, 672, 384, 0]:
			var made := drive(false, team)
			made._new_drive(Match.RIVAL, 40)
			made._teams[0].defense_left[family] = left
			made._teams[1].hand = Rules.FAMILIES.map(func(f): return {id = 200 + f, family = f, effect = ""})
			var scheme: Dictionary = made.schemes()[family]
			var extra: int = [6, 6, 4, 3][family]
			same(scheme.turnover, Rules.left_of(extra, left) + (-2 if family == 2 else 0), "the scheme's own card")
			var coach: Array = scheme.helpers.filter(func(one): return one.name == "TAKEAWAYS").map(func(one): return one.by)
			var part := Rules.left_of(extra, left) - Rules.left_of(extra - 1, left)
			same(coach, [part] if part else [], "the coach on it")
			made._set_scheme(Match.YOU, scheme)
			for card in made._read_hand(Match.RIVAL, false):
				same([card.helpers.filter(func(one): return one.name == "TAKEAWAYS").map(func(one): return one.by), card.your_perk_chance, card.inside.turnover], [coach, scheme.perk_chance, scheme.turnover], "and on each of their plays")


func drive_tired(team: Dictionary, left: int) -> RefCounted:
	var made := drive(false, team)
	made._teams[0].offense_left[1] = left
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
