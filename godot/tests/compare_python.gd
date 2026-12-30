extends SceneTree
## Plays recorded matches (make/record_python.py) again by the Godot rules, and compares every card, scheme, and result.
##     RECORDED=out.json Godot --headless --path godot --script tests/compare_python.gd

const Match = preload("res://rules/match.gd")
const Ai = preload("res://rules/rival_ai.gd")

## The practice match's own numbers, where the full game has moved on: {name: {what it moves: how much}}.
const THEIRS := {"HOME RUN": {big_play = 5}, "CLUTCH": {window = 3}, "LAST STAND": {window = -2}, "BALL HAWK": {turnover = 3}, "GROWS": {window = 1}, "REPEAT": {window = 2},
	"RED ZONE": {window = 3}, "WEAR DOWN": {next_scheme = 2}, "FRESH LEGS": {big_play = 0}}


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


func _initialize() -> void:
	var all: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("RECORDED")))
	var cards := 0
	var events := 0
	var wrong := []
	for spot in 101:
		if Ai.field_goal_percent(spot) != int(all.field_goals[spot]):
			wrong.append("field goal from %d" % spot)
	for one in all.matches:
		var dice := {}
		for name in one.streams:
			dice[name] = Replay.new(one.streams[name])
		var game := Match.new(_whole(one.team), _whole(one.rival), 0, dice)
		game.tries = false
		game.bar_power = 10  # and a bar costs 10 power
		for team in game._teams:  # that match holds 4 cards
			team.hand_size = 4
			for rows in team._offense.values() + team._defense.values() + team._cards.values():
				for row in rows:
					row[1].by = THEIRS.get(row[1].name, {}).get(row[1].moves, row[1].by)
		game.start_with(int(one.toss))  # the coin toss is new, so only it isn't compared
		for i in one.steps.size():
			var step: Dictionary = one.steps[i]
			var hand := game.hand().map(func(c): return [c.id, c.low, c.high, c.big_play, c.turnover, c.miss, c.loss, c.power, c.half_bars, c.seconds])
			cards += hand.size()
			var seen := [hand, game.schemes().map(func(s): return [s.stops, s.bars]), [game.can_punt(), game.can_field_goal()]]
			if seen != [_whole(step.hand), _whole(step.schemes), step.kicks]:
				wrong.append("match %d step %d shows %s, not %s" % [one.seed, i, seen, [step.hand, step.schemes, step.kicks]])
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
