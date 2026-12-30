extends SceneTree
## The match as it is ("now") or in the look of the run's screens ("new"), at one size, to compare. The new look is only made here, in
## memory: the match's own files stay as they are.
##     SHOTS_TO=folder Godot --path godot --script tests/match_look.gd -- 1280x720 now | new

const COLORS := {"Color(\"0e1016\")": "Color(\"323940\")", "Color(\"1a2029\")": "Color(\"1e2327\")", "Color(\"2c3542\")": "Color(\"454f57\")",
	# offense red, defense blue: a shield is a scheme, and a face's file says which side he is on
	"play_color(scheme)": "BLUE", "play_color(families[i])": "BLUE", "48, play_color(family), Color.WHITE)": "48, BLUE, Color.WHITE)",
	"burst(photo, play_color(family))\n		head(face, area": "burst(photo, BLUE if position_name in Rules.DEFENDERS else RED)\n		head(face, area",
	"-4, -4), 9), play_color(family))": "-4, -4), 9), BLUE if position_name in Rules.DEFENDERS else RED)",
	"burst(photo, play_color(family))\n	head(face, photo": "burst(photo, BLUE if face.begins_with(\"linebacker\") else RED)\n	head(face, photo",
	"play_color(what.family)": "BLUE if on_defense else RED", "RED if labels[i][1] else BLUE": "[RED, BLUE][i]",
	"Color(\"a81a17\") if gain": "(BLUE if Perks.for_defense(Perks.HEAD, name) else RED).darkened(0.3) if gain",
	"return RED if Rules.is_run(family) else BLUE": "return RED"}

var room := SubViewport.new()
var screen
var end := ""


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	end = "-" + args[0]
	if args[1] == "new":
		_repaint()
	var numbers := args[0].trim_prefix("iphone-").split("x")
	room.size = Vector2i(int(numbers[0]), int(numbers[1]))
	var made: Array = load("res://match_main.gd").shape(Vector2(room.size))
	screen = load("res://match_screen.gd").new()
	room.size_2d_override = Vector2i(made[0])
	room.size_2d_override_stretch = true
	room.msaa_2d = Viewport.MSAA_4X
	room.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(room)
	room.add_child(screen)
	screen.fit_to(made[0], made[1], made[2])
	await process_frame
	screen.set_process(false)
	await _all("match-%s-" % args[1])
	print("PICTURES match ", args)
	quit()


## Before anything loads them, the match's parts get the other field, boxes, flat colors, and colors by side.
func _repaint() -> void:
	var parts: GDScript = load("res://parts/parts.gd")
	var code := parts.source_code
	for color in COLORS:
		assert(color in code)
		code = code.replace(color, COLORS[color])
	var theirs: String = FileAccess.get_file_as_string("res://parts/screen_parts.gd")
	for name in ["func turf(", "func burst("]:
		code = code.replace(_piece(code, name), _piece(theirs, name))
	code += "\n\n" + _piece(theirs, "static func flat(") + "\n"
	parts.source_code = code
	assert(parts.reload(true) == OK)


static func _piece(code: String, name: String) -> String:
	var from := code.find(name)
	var to := code.find("\n\n\n", from)
	return code.substr(from, to - from)


func _save(name: String) -> void:
	screen.settle()
	await process_frame
	RenderingServer.force_draw(false)
	RenderingServer.force_draw(false)
	room.get_texture().get_image().save_png(OS.get_environment("SHOTS_TO").path_join(name + end + ".png"))


## Your drive with a card picked, the scheme to choose, and how a big play ended.
func _all(start: String) -> void:
	var teams = load("res://rules/teams.gd")
	var team: Dictionary = teams.whole(teams.balanced()).merged({heads = ["RUN HEAVY", "WEAR DOWN"], assistants = ["OPEN FIELD", "BALL-SECURITY CLINIC", "FOURTH-QUARTER CONDITIONING"]}, true)
	var phase: Dictionary = load("res://rules/match.gd").Phase
	var kept := {}
	screen.start(8, team)
	var rng := RandomNumberGenerator.new()
	rng.seed = 8
	for step in 900:
		if kept.size() == 3:
			return
		match screen.mode:
			"panel":
				var panel: Dictionary = screen.panels[0]
				if panel.shout.begins_with("TOUCHDOWN") and not kept.has("result"):
					kept.result = true
					await _save(start + "result")
				screen.press(panel.answers[0].id)
			"choose":
				var kind := "defense" if screen.game.phase == phase.SCHEME else "offense"
				screen._pick(1)
				if not kept.has(kind):
					kept[kind] = true
					await _save(start + kind)
				screen.play(rng.randi_range(0, screen.cards.size() - 1))
			"act": screen._next()
	print("ERROR: not every moment came up: ", kept)
