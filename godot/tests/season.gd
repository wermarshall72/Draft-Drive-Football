extends SceneTree
## Prints one whole run in plain words, or how many runs end.   Godot --headless --path godot --script tests/season.gd -- number difficulty
## ... -- count difficulty first many: only one line, for make/seasons.sh to add up.

const Season = preload("res://rules/season.gd")
const Player = preload("res://tests/season_player.gd")


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var difficulty := args[1].to_upper()
	if not Season.Rivals.LEVELS.has(difficulty):
		print("Pick easy, standard, or hard.")
	elif args.size() < 4:
		Player.play(Season.begin("OWLS", "2340c4", difficulty, int(args[0])), func(line): print(line))
	else:
		for number in range(int(args[2]), int(args[2]) + int(args[0])):
			var run: Season = Season.begin("OWLS", "2340c4", difficulty, number)
			Player.play(run, func(_line): pass)
			var results: String = "".join(run.history.map(func(one): return one.result[0]))
			print("RUN|%s|%s|%d|%d|%s" % [difficulty, run.ending, run.record()[0], run.record()[1], results])
	quit()
