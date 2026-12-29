extends SceneTree
## Plays matches and saves a picture of every kind of moment, at one size.
##     SHOTS_TO=folder Godot --path godot --script tests/pictures.gd -- 1280x720 | 960x540 | iphone-2556x1179

const Screen = preload("res://match_screen.gd")
const Main = preload("res://match_main.gd")
const Kit = preload("res://parts/kit.gd")
const P = preload("res://rules/match.gd").Phase

var room := SubViewport.new()
var screen := Screen.new()
var saved := {}
var folder := OS.get_environment("SHOTS_TO")
var size_name: String


func _initialize() -> void:
	size_name = OS.get_cmdline_user_args()[0]
	var numbers := size_name.trim_prefix("iphone-").split("x")
	room.size = Vector2i(int(numbers[0]), int(numbers[1]))
	var made := Main.shape(Vector2(room.size))
	room.size_2d_override = Vector2i(made[0])
	room.size_2d_override_stretch = true
	room.msaa_2d = Viewport.MSAA_4X
	room.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(room)
	room.add_child(screen)
	screen.fit_to(made[0], made[1], made[2])
	await process_frame  # a node starts its own clock when it is ready, so stop it after that
	screen.set_process(false)
	for number in range(1, 40):
		screen.start(number)
		await _match(number)
	for problem in Kit.problems:
		print("CHECK ", size_name, " ", problem)
	print("PICTURES ", size_name, " ", saved.size(), " ", saved.keys())
	quit()


func _save(name: String) -> void:
	if saved.has(name) or name.length() > 60:
		return
	saved[name] = true
	screen.settle()
	await process_frame
	RenderingServer.force_draw(false)
	RenderingServer.force_draw(false)
	room.get_texture().get_image().save_png(folder.path_join("%s-%s.png" % [name, size_name]))


func _match(number: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = number
	var steps := 0
	while steps < 900:
		steps += 1
		match screen.mode:
			"panel":
				var panel: Dictionary = screen.panels[0]
				screen.pointer = Vector2(-1, -1)
				await _save("panel-" + panel.shout.replace(screen.game.rival.name, "rival").to_lower().replace(" ", "-").replace("!", "").replace("?", "").replace("'", ""))
				if panel.shout.ends_with("WIN!") or panel.shout.ends_with(" WIN"):
					return
				var other: bool = panel.answers.size() == 2 and rng.randf() < 0.6
				screen.press(panel.answers[int(other)].id)
			"choose":
				var kind := "defense" if screen.game.phase == P.SCHEME else "two" if screen.game.phase == P.TWO else "fourth-down" if screen.game.down == 4 else "late" if screen.game.can_field_goal() else "offense"
				screen.pointer = Vector2(-1, -1)
				screen._pick(-1)
				await _save("choose-" + kind)
				var at := rng.randi_range(0, screen.cards.size() - 1)
				screen.pointer = screen.top.card_rect(at, screen.cards.size()).get_center() + Vector2(50, 0)
				screen._pick(at)
				await _save("choose-%s-picked" % kind)
				if kind == "offense" and number == 2:
					screen.press("book")
					await _save("playbook")
					screen.press("book") if screen.book else null
				if screen.game.can_field_goal() and rng.randf() < 0.5:
					screen.press("field_goal")
				elif screen.game.can_punt() and rng.randf() < 0.5:
					screen.press("punt")
				else:
					screen.play(at)
			"act":
				var event: Dictionary = screen.queue[0]
				var times: Array = screen._times(event)
				var name := "act-%s-%s" % ["you" if event.side == 0 else "rival", event.kind]
				if event.has("result") and event.side == 0:
					name += "-" + event.result
				elif event.has("good"):
					name += "-good" if event.good else "-missed"
				if times[0]:
					screen.time = times[0] * (0.5 if event.kind in ["kickoff", "punt"] else 1.0)
					if event.kind not in ["kickoff", "punt"]:
						screen._known(event)
						screen.time += 0.3
					screen.bits = []
					if event.side == 0 or screen.plays.size() == 3 or event.kind != "play":
						await _save(name)
				screen._next()
