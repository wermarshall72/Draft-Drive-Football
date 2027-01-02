extends SceneTree
## How often the first hand of a drive leaves only one scheme the rival could have called, for someone who works it all out: from the windows alone, and with
## the chances too. The good player's runs.   Godot --headless --path godot --script tests/first_hand.gd -- runs first_seed difficulty   (make/first_hand.sh)
const Season = preload("res://rules/season.gd")
const Match = preload("res://rules/match.gd")
const Rules = preload("res://rules/play_rules.gd")
const Rivals = preload("res://rules/rivals.gd")
const Player = preload("res://tests/season_player.gd")
const Good = preload("res://tests/good_player.gd")
class Watch extends "res://tests/good_player.gd":
	var run
	var seen := {}
	var last := ""
	func watch(made) -> void:
		if made.phase != Match.Phase.OFFENSE or made._teams[0].plays: return
		var key := "%d %d" % [made.get_instance_id(), made._rival_past.size()]
		if key == last: return
		last = key
		var at := "%02d" % (run.week + run.playoff_round)
		var n := possible(made, run)
		seen[at] = seen.get(at, [0, 0, 0, 0])
		seen[at][0] += 1
		seen[at][1] += int(n[0] == 1)
		seen[at][2] += int(n[1] == 1)
		seen[at][3] += n[0]
	static func possible(made, run) -> Array:
		var row: Array = Rivals.row(run.difficulty, run.week, run.playoff_round)
		var found := [0, 0]
		var cards: Array = made._read_hand(0, false)
		for what in 2:
			var numbers: Array = ["low", "high"] + ([] if what == 0 else ["big_play", "turnover", "miss", "loss"])
			for scheme in 4:
				found[what] += int(range(5, 6 + (row[3] + 3) / 4).any(func(stops):
					return range(-56 + row[1], 77 + row[1]).any(func(against):  # down to none of his stamina left
						return cards.all(func(card):
							var c := Rules.pushed(card, Rules.power_yards(card.inside.power, against) + Rules.scheme_yards({family = scheme, stops = stops}, card.family))
							return numbers.all(func(n): return c[n] == card[n])))))
		return found
func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	for number in range(int(a[1]), int(a[1]) + int(a[0])):
		var run = Season.begin("OWLS", "2340c4", a[2].to_upper(), number)
		var who := Watch.new()
		who.run = run
		_play(run, who)
		print("HAND|", JSON.stringify(who.seen))
	quit()
func _play(run, who) -> void:
	while run.phase != Season.Phase.OVER:
		match run.phase:
			Season.Phase.HEADS: Player._pick_heads(run, func(_l): pass, who)
			Season.Phase.DRAFT: Player._draft(run, func(_l): pass, who)
			Season.Phase.SHOP: Player._shop(run, func(_l): pass, who, {})
			Season.Phase.MATCH:
				while run.game.phase != Match.Phase.OVER:
					who.watch(run.game)
					var c: Array = Good.choose(run.game)
					Player._do(run, c[0], c[1])
				Player._do(run, "finish_match")
