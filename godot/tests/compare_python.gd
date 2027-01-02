extends SceneTree
## The parts of the Python practice match that still apply. Every play's numbers for each push and scheme (rested, no items), the field goal odds, and whole
## recorded matches (make/record_python.py): hands, seconds, kicks, downs, spots, the clock, drives, scores, and what the rival does on 4th down.
## Not compared, because they changed on purpose: who faces whom, stamina, what tires a scheme, how bonuses move a window, and the sizes of perks and cards.
## So each snap rolls with the numbers that were recorded for it.
##     RECORDED=out.json Godot --headless --path godot --script tests/compare_python.gd

const Match = preload("res://rules/match.gd")
const Ai = preload("res://rules/rival_ai.gd")
const Rules = preload("res://rules/play_rules.gd")
const NUMBERS := ["low", "high", "big_play", "turnover", "miss", "loss"]



## A match whose snaps have the recorded numbers, and whose rival plays the recorded cards.
class Flow extends Match:
	var snaps: Array

	func _rival_card() -> Dictionary:
		for _card in _teams[RIVAL].hand:  # it thought about each of them
			_rival_plays_dice.gauss(0.0, 1.0)
		var card := _read_card(RIVAL, _teams[RIVAL].hand.filter(func(one): return one.id == int(snaps[0][0]))[0], false)
		card.guess = card
		return card

	func _roll(card: Dictionary) -> Dictionary:
		var one: Array = snaps.pop_front()
		assert(card.id == int(one[0]))
		for i in 6:
			card[NUMBERS[i]] = int(one[i + 1])
		return super(card)


class Replay:
	var log: Array
	var at := 0
	func _init(what: Array) -> void: log = what
	func _next():
		at += 1
		return log[at - 1]
	func roll() -> float: return _next()
	func between(_low: int, _high: int) -> int: return int(_next())
	func gauss(_middle: float, _spread: float) -> float: return _next()
	func weighted(_weights: Array) -> int: return int(_next())
	func shuffled(cards: Array) -> Array:
		return _next().map(func(id): return cards.filter(func(card): return card.id == int(id))[0])


func _whole(value):  # JSON gives every number back as a float
	if value is float: return int(value)
	if value is Array: return value.map(_whole)
	if value is Dictionary:
		var made := {}
		for key in value: made[key] = _whole(value[key])
		return made
	return value


func _scene(s: Dictionary) -> Array:
	return [s.ball, s.spot, s.down, s.to_go, s.clock, s.half, s.score[0], s.score[1]]


## A rested play in an even matchup but for these yards of bonus or matchup, and this scheme.
func _numbers(family: int, matchup: int, yards := 0, scheme := {}) -> Array:
	var who := {power = 50 + 10 * matchup, against = 50, full_power = 50, stamina = Rules.FULL, scheme = scheme, yards = yards, max_yards = 0, big_play = 0, turnover = 0, miss = 0, loss = 0}
	var card := Rules.read_card(family, who)
	return NUMBERS.map(func(name): return card[name])


func _initialize() -> void:
	var all: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("RECORDED")))
	var cards := 0
	var events := 0
	var wrong := []
	for spot in 101:
		if Ai.field_goal_percent(spot) != int(all.field_goals[spot]):
			wrong.append("field goal from %d" % spot)
	for family in 4:
		for push in range(-20, 21):
			if _numbers(family, push) != _whole(all.pushed[family][push + 20]):
				wrong.append("play %d pushed %d: %s, not %s" % [family, push, _numbers(family, push), all.pushed[family][push + 20]])
		if _numbers(family, 0, 3) != _whole(all.pushed[family][23]):
			wrong.append("play %d with a bonus" % family)
		for scheme in 4:
			if _numbers(family, 0, 0, Rules.read_scheme(scheme)) != _whole(all.matrix[scheme][family]):
				wrong.append("play %d against scheme %d" % [family, scheme])
	for one in all.matches:
		var dice := {}
		for name in one.streams:
			dice[name] = Replay.new(one.streams[name])
		var game := Flow.new(_whole(one.team), _whole(one.rival), 0, dice)
		game.tries = false
		game.snaps = one.snaps
		for team in game._teams:  # that match holds 4 cards
			team.hand_size = 4
		game.start_with(int(one.toss))  # the coin toss is new, so only it isn't compared
		for i in one.steps.size():
			var step: Dictionary = one.steps[i]
			var hand := game.hand().map(func(c): return [c.id, c.seconds])
			cards += hand.size()
			var seen := [hand, [game.can_punt(), game.can_field_goal()]]
			if seen != [_whole(step.hand), step.kicks]:
				wrong.append("match %d step %d shows %s, not %s" % [one.seed, i, seen, [step.hand, step.kicks]])
				break
			var got := []
			match step.choice[0]:
				"kick": got = game.kick()
				"punt": got = game.punt()
				"field_goal": got = game.kick_field_goal()
				"play": got = game.play(int(step.choice[1]))
				"scheme": got = game.choose_scheme(int(step.choice[1]))
			events += got.size()
			var plain := got.map(func(e): return [e.kind, e.side, e.get("yards", 0), e.end] + _scene(e.before) + _scene(e.after))
			if plain != _whole(step.events):
				wrong.append("match %d step %d: %s, not %s" % [one.seed, i, plain, step.events])
				break
		if game.phase != Match.Phase.OVER:
			wrong.append("match %d isn't over" % one.seed)
	for line in wrong.slice(0, 4):
		print("WRONG ", line.left(700))
	print("COMPARED %d matches, %d cards, %d plays and kicks with the Python game, wrong: %d" % [all.matches.size(), cards, events, wrong.size()])
	quit(1 if wrong else 0)
