extends SceneTree
## Picks a team on the try-out page and plays whole matches in the real window with a simulated mouse or finger, checking what each press does.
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
var main_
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
	main_ = main
	await _wait(3)
	if args.size() > 1:
		root.size = Vector2i(int(args[1].split("x")[0]), int(args[1].split("x")[1]))
		await _wait(4)
	var number := 0
	var limit := Time.get_ticks_msec() + 40000
	while Time.get_ticks_msec() < limit and (number < 6 or not (kinds.has("KICK INSTEAD") and kinds.has("two played") and kinds.has("CHALLENGE") and kinds.has("coach box") and kinds.has("DISCARD PILE") and kinds.has("turned over"))):
		number += 1
		await _pick_team(number)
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


## The try-out page by hand: the first match plain, then random teams, changed by pressing things.
func _pick_team(number: int) -> void:
	main_.show_try_out()
	await _wait(2)
	var page = main_.try_out
	var press := func(title: String):
		for one in page.cells():
			if one.title == title:
				await _press(one.rect.get_center())
				return
		_bad("no %s on the try-out page" % title)
	await press.call("CLEAR")
	if number > 1:
		await press.call("RANDOM TEAM")
		var rng := RandomNumberGenerator.new()
		rng.seed = number
		for tab in 5:
			await _press(page.cells()[tab].rect.get_center())
			if page.tab != tab:
				_bad("tab %d didn't open" % tab)
			var all: Array = page.cells()
			var choices := range(all.size()).filter(func(i): return all[i].rect.position.y > page.page.safe.position.y + 50 and all[i].rect.end.y < page.page.safe.end.y - 52)
			for i in 3:
				var at: int = choices[rng.randi_range(0, choices.size() - 1)]
				var before := str(page.team)
				await _press(page.cells()[at].rect.get_center())
				if str(page.team) == before and not page.cells()[at].get("dim", false):
					_bad("%s did nothing" % page.cells()[at].title)
		if number % 3 == 0 and page.team.cards.all(screen.Perks.is_play):
			await _press(page.cells()[4].rect.get_center())
			await press.call("CHALLENGE")
			if page.team.cards.all(screen.Perks.is_play):
				_bad("no CHALLENGE was added")
		if number == 2:
			page.team.heads = ["BIG HAND", "WEAR DOWN"]
	if number == 3:  # there and back again
		await press.call("BACK TO MATCH") if page.playing else null
		if screen.visible:
			var key := InputEventKey.new()
			key.keycode = KEY_ESCAPE
			key.pressed = true
			key.device = SIMULATED
			root.push_input(key)
			await _wait(2)
			if screen.visible: _bad("escape didn't open the try-out page")
	await press.call("PLAY")
	if not screen.visible or screen.game.phase != P.TOSS or str(screen.team) != str(page.team):
		_bad("PLAY didn't start your team")


## The coaches who light up are exactly the ones the rules name for the card picked.
func _check_lights(helpers: Array) -> void:
	var names := {}
	for one in helpers: names[one.name] = true
	if screen._lit().keys() != names.keys():
		_bad("lit %s, not %s" % [screen._lit().keys(), names.keys()])
	kinds["lit"] = kinds.has("lit") or not helpers.is_empty()


## The discard pile opens over the match and closes three ways, and nothing behind it can be pressed.
func _look_at_pile() -> void:
	var before := str([screen.game.scene(), screen.mode, screen.cards.size()])
	await _button("discard")
	if not screen.opened or screen.piles.discard.map(func(card): return card.id) != screen.game.piles().discard.map(func(card): return card.id):
		_bad("the discard pile opened wrong")
	await _press(screen.top.list_rect(screen.piles.discard.size()).get_center())
	if not screen.opened:
		_bad("a press on the list closed it")
	kinds["DISCARD PILE"] = kinds.get("DISCARD PILE", 0) + 1
	match int(kinds["DISCARD PILE"]) % 3:
		0: await _button("close")
		1: await _button("discard")
		2: await _press(screen.top.pause_rect().get_center())
	if screen.opened or str([screen.game.scene(), screen.mode, screen.cards.size()]) != before:
		_bad("the discard pile didn't close, or changed something")


## A thumb goes down on one assistant coach and slides to the next.
func _slide_thumb() -> void:
	var rows := [screen.coaches[2].rect.get_center(), screen.coaches[3].rect.get_center()]
	for one in [[InputEventScreenTouch.new(), rows[0]], [InputEventScreenDrag.new(), rows[1]], [InputEventScreenTouch.new(), rows[1]]]:
		if one[0] is InputEventScreenTouch:
			one[0].pressed = one[1] == rows[0]
		await _send(one[0], one[1])
	if screen.coach != 3:
		_bad("a thumb slid to the next coach, and coach %d shows" % screen.coach)
	kinds["thumb"] = true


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
				if rng.randf() < 0.1:
					await _look_at_pile()
				if screen.game.can_challenge() and rng.randf() < 0.5:
					kinds["CHALLENGE " + panel.shout] = true
					while screen.clock - screen.chosen_at < 0.22:
						await _wait()
					if touch:
						await _press(screen.spot(0).get_center())
						if screen.picked != 0 or screen.mode != "panel":
							_bad("the first tap on a Challenge played it")
					await _press(screen.spot(0).get_center())
				else:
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
				var at := rng.randi_range(0, screen.cards.size() - 1)
				var where: Vector2 = screen.spot(at).get_center()
				if screen.coming.has(at) and not screen.touching:  # a press on a card still on its way only turns it over
					var unplayed: Dictionary = game.scene()
					await _press(where)
					if screen.coming or screen.picked != at or game.scene() != unplayed:
						_bad("a press on a card on its way: %s, picked %d" % [screen.coming, screen.picked])
					kinds["turned over"] = true
				while screen.coming:
					await _wait()
				if touch and number == 1:
					kinds["turned over"] = true
				if rng.randf() < 0.05:
					await _look_at_pile()
				if game.phase == P.OFFENSE: kinds["%d cards" % screen.cards.size()] = true
				# first the details, and nothing is played
				if touch:
					if screen.picked == at:
						await _press(Vector2(3, 3))
					await _press(where)
				else:
					await _send(InputEventMouseMotion.new(), where)
				if screen.picked != at or screen.mode != "choose" or game.scene() != place:
					_bad("first look at card %d: picked %d, %s, pointer %s for %s" % [at, screen.picked, screen.mode, screen.pointer, where])
				_check_lights(screen.cards[at].get("helpers", []))
				if screen.coaches and rng.randf() < 0.1:
					var who := rng.randi_range(0, screen.coaches.size() - 1)
					await _press(screen.coaches[who].rect.get_center())
					if screen.coach != who or screen.picked != -1 or game.scene() != place:
						_bad("coach %d didn't show" % who)
					kinds["coach box"] = true
					if touch and screen.coaches.size() > 3:
						await _slide_thumb()
				elif screen.cards.back().get("can", true) == false and screen.cards.size() > 1 and rng.randf() < 0.3:
					for i in 2:
						await _press(screen.spot(screen.cards.size() - 1).get_center())
					if screen.mode != "choose" or game.scene() != place:
						_bad("a Challenge with nothing to undo did something")
				elif game.can_challenge() and rng.randf() < 0.3:
					var before: Dictionary = game._undo
					var ready: int = range(screen.cards.size()).filter(func(i): return screen.cards[i].get("can", false))[0]
					for i in 1 + int(touch and screen.picked != ready):
						await _press(screen.spot(ready).get_center())
					kinds["CHALLENGE"] = true
					if game.can_challenge() or game.spot != before.spot or game.down != before.down or game.score != before.score:
						_bad("the challenge undid nothing")
				elif rng.randf() < 0.05 and game.phase != P.SCHEME:
					await _button("book")
					if screen.visible: _bad("PLAYBOOK did nothing")  # it is the game's page; here the try-out page takes its place
					main_.show_match()
					await _wait(2)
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
					var does: bool = screen.cards[at].get("can", true)
					await _press(where)
					if phase == P.TWO: kinds["two played"] = true
					if does and screen.mode == "choose" and screen.queue.is_empty() and game.scene() == place:
						_bad("card %d wasn't played" % at)
	return false
