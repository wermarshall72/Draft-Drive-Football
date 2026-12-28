extends SceneTree
## How often a careful player wins, with perks and without.   Godot --headless --path godot --script tests/measure.gd [-- matches first_seed]

const Rules = preload("res://rules/play_rules.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
const Ai = preload("res://rules/rival_ai.gd")


func _worth(made, card: Dictionary) -> float:
	var reach := 0.0
	for yards in range(card.low, card.high + 1):
		reach += 1.0 if yards >= made.to_go else 0.0
	reach *= (100 - card.turnover - card.miss - card.loss) / 100.0 / (card.high - card.low + 1)
	var value: float = Ai.expected_gain(card) + (3 + made.down) * reach
	if made.down >= 3:
		value -= 1.5 * (1 - reach) * maxf(0, made.to_go - Ai.average(card)) / (5 - made.down)
	return value


func _play(made) -> int:
	var choices := 0
	while made.phase != Match.Phase.OVER:
		choices += 1
		match made.phase:
			Match.Phase.KICK: made.kick()
			Match.Phase.TRY: made.kick_try()
			Match.Phase.SCHEME:
				var options: Array = made.schemes().filter(func(s): return Rules.is_run(s.family) == made.rival.run_heavy)
				options.sort_custom(func(a, b): return a.stops > b.stops)
				made.choose_scheme(options[0].family)
			_:
				var lead: int = made.score[0] - made.score[1]
				var kick := "field_goal" if Ai.last_chance_kick(made.spot, made.clock, made.half, lead) else Ai.fourth_down(made.spot, made.to_go, made.clock, made.half, lead) if made.down == 4 else "go"
				if kick == "field_goal" and made.can_field_goal():
					made.kick_field_goal()
				elif kick == "punt":
					made.punt()
				else:
					var hand: Array = made.hand()
					hand.sort_custom(func(a, b): return _worth(made, a) > _worth(made, b))
					made.play(hand[0].id)
	return choices


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var count := int(args[0]) if args.size() > 0 else 1000
	var first := int(args[1]) if args.size() > 1 else 0
	for with_perks in [false, true]:
		var wins := 0
		var choices := 0
		var points := [0, 0]
		for number in range(first, first + count):
			var made := Match.new(Teams.balanced(with_perks), Teams.rival(number), number)
			choices += _play(made)
			wins += 1 if made.score[0] > made.score[1] else 0
			for side in 2: points[side] += made.score[side]
		print("MEASURED perks %s: wins %.1f%%, points %.1f to %.1f, %.0f choices a match" % [with_perks, 100.0 * wins / count, points[0] / float(count), points[1] / float(count), choices / float(count)])
	quit()
