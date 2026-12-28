extends SceneTree
## Plays whole matches in the real window with a simulated mouse or finger, checking what each press does.
##     Godot --path godot --script tests/play_window.gd -- mouse | touch [1280x720 or another window]

const P = preload("res://rules/match.gd").Phase
const SIMULATED := 99  # so a real mouse crossing the window can't join in
var screen
var touch := false
var wrong := 0
var presses := 0
var kinds := {}
var slowest := 0.0
var frames := 0
var total := 0.0


class Window_ extends "res://match_main.gd":
	func _input(event: InputEvent) -> void:
		if event.device == SIMULATED:
			super(event)


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	touch = args[0] == "touch"
	seed(5)
	var main := Window_.new()
	main.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(main)
	screen = main.screen
	await _wait(3)
	if args.size() > 1:
		root.size = Vector2i(int(args[1].split("x")[0]), int(args[1].split("x")[1]))
		await _wait(4)
	var number := 0
	var limit := Time.get_ticks_msec() + 30000
	while Time.get_ticks_msec() < limit and (number < 3 or not (kinds.has("KICK INSTEAD") and kinds.has("two played"))):
		number += 1
		screen.start(number * 11)
		screen.speed = 1.0 if number == 1 else 25.0  # the first at its real pace, cut short by presses
		if not await _match(number):
			_bad("match %d never ended" % number)
	print("PLAYED %s in %s: %d matches, %d presses, wrong: %d, %s; frames %.1f ms on average, slowest %.0f" % [args[0], root.size, number, presses, wrong, kinds, total / frames, slowest])
	quit(1 if wrong else 0)


func _bad(what: String) -> void:
	wrong += 1
	print("WRONG ", what)


func _wait(count := 1) -> void:
	for i in count:
		var from := Time.get_ticks_usec()
		await process_frame
		var took := (Time.get_ticks_usec() - from) / 1000.0
		frames += 1
		total += took
		slowest = maxf(slowest, took)


func _send(event: InputEvent, at: Vector2) -> void:
	event.device = SIMULATED
	event.position = root.get_final_transform() * at
	root.push_input(event)
	await _wait()


func _press(at: Vector2) -> void:
	presses += 1
	if not touch:
		await _send(InputEventMouseMotion.new(), at)
	for down in [true, false]:
		var event: InputEvent = InputEventScreenTouch.new() if touch else InputEventMouseButton.new()
		if not touch:
			event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		await _send(event, at)


func _button(id: String) -> void:
	for one in screen.buttons():
		if one.id == id:
			await _press(one.rect.get_center())
			return
	_bad("no button " + id)


func _match(number: int) -> bool:
	var rng := RandomNumberGenerator.new()
	rng.seed = number
	for step in 4000:
		match screen.mode:
			"panel":
				var panel: Dictionary = screen.panels[0]
				if screen.game.phase == P.OVER and screen.panels.size() == 1:
					return true
				var before: Array = screen.panels
				var id: String = panel.answers[-1].id if panel.answers.size() == 2 and rng.randf() < 0.8 else panel.answers[0].id
				kinds[panel.shout.replace(screen.game.rival.name, "RIVAL")] = true
				await _button(id)
				if screen.mode == "panel" and not screen.panels.is_empty() and screen.panels[0] == panel:
					_bad("%s did nothing" % id)
			"act":
				if screen._rival_drive() and rng.randf() < 0.05:
					await _button("skip")
				elif rng.randf() < 0.03:
					await _press(screen.top.card_rect(rng.randi_range(0, 3)).get_center())  # hurry it along
				else:
					await _wait()
			"choose":
				while screen.clock - screen.chosen_at < 0.22:
					await _wait()
				var game = screen.game
				var place: Dictionary = game.scene()
				var at := rng.randi_range(0, 3)
				var where: Vector2 = screen.top.card_rect(at).get_center()
				# first the details, and nothing is played
				if touch:
					if screen.picked == at:
						await _press(Vector2(3, 3))
					await _press(where)
				else:
					await _send(InputEventMouseMotion.new(), where)
				if screen.picked != at or screen.mode != "choose" or game.scene() != place:
					_bad("first look at card %d: picked %d, %s, pointer %s for %s" % [at, screen.picked, screen.mode, screen.pointer, where])
				if rng.randf() < 0.05 and game.phase != P.SCHEME:
					await _button("book")
					if not screen.book: _bad("the playbook didn't open")
					await _button("book")
					if screen.book: _bad("the playbook didn't close")
					kinds["PLAYBOOK"] = true
				elif game.phase == P.TWO and rng.randf() < 0.4:
					await _button("kick_try")
					kinds["KICK INSTEAD"] = true
				elif game.can_field_goal() and rng.randf() < 0.5:
					await _button("field_goal")
					kinds["FIELD GOAL"] = true
				elif game.can_punt() and rng.randf() < 0.5:
					await _button("punt")
					kinds["PUNT"] = true
				else:
					if touch and screen.picked != at:
						await _press(where)
					var phase: int = game.phase
					await _press(where)
					if phase == P.TWO: kinds["two played"] = true
					if screen.mode == "choose" and screen.queue.is_empty() and game.scene() == place:
						_bad("card %d wasn't played" % at)
	return false
