extends SceneTree
## Plays whole runs through the real screens in the real window, with a simulated mouse or finger: coach pick to an ending, with everything a
## shop sells, selling, slots, a canceled card pick, a Bye Week, and the playoffs. On every kind of screen, and in the middle of a match, it closes the
## game and goes on. Then it makes the same decisions without any screen, and the run must be the same after each. A strong team goes to the
## playoffs with everything bought; a poor one gets fired, and then a run is quit.
##     DRAFT_DRIVE_SAVE_FOLDER=folder Godot --path godot --script tests/play_run.gd -- mouse | touch, strong | poor, [log | nolog] [1280x720 or another window]

const Game = preload("res://game.gd")
const Season = preload("res://rules/season.gd")
const Match = preload("res://rules/match.gd")
const Good = preload("res://tests/good_player.gd")
const Careful = preload("res://tests/careful.gd")
const P = Match.Phase
const SIMULATED := 99  # so a real mouse crossing the window can't join in
const LIMIT := 75.0  # seconds, for all of it
const PRESSES := {call_toss = ["tails", "heads"], choose_ball = ["kick_first", "receive"], challenge = "challenge", kick_try = "kick_try", go_for_two = "two", punt = "punt", kick_field_goal = "field_goal"}

var game: Control
var touch := false
var keeps_log := true
var wrong := 0
var presses := 0
var seen := {}  # what has come up: screens, purchases, ...
var gone_on := {}  # screens the game was closed on
var made := []  # [what, with, the run after it], and what the test gave itself: ["ap", amount]
var dice := RandomNumberGenerator.new()
var frames := 0
var spent := 0.0


class Window_ extends "res://game.gd":
	var told := Callable()

	func _input(event: InputEvent) -> void:
		if event.device == SIMULATED:
			super(event)

	func decide(what: String, with := []) -> Dictionary:
		var before := with.duplicate()
		var playing = run
		var done := super(what, with)
		if not done.why:
			told.call(what, before, playing)
		return done


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	assert(OS.get_environment("DRAFT_DRIVE_SAVE_FOLDER") != "", "never the real saves")
	touch = args[0] == "touch"
	keeps_log = "nolog" not in args
	dice.seed = 7 if touch else 3
	seed(11 if touch else 12)
	await _wait(3)
	if "x" in args[-1]:
		root.size = Vector2i(int(args[-1].split("x")[0]), int(args[-1].split("x")[1]))
		await _wait(4)
	await _open()
	await _first_time()
	var from := Time.get_ticks_msec()
	var runs := []
	var strong := "strong" in args
	var level := "EASY" if strong else "HARD"
	await _new_run(level)
	runs.append(await _run(strong, from + int(1000 * LIMIT)))
	_same_without_screens(level)
	for one in ["next day"] if not strong else ["ASSISTANT", "UPGRADE", "TRANSFER", "BYE WEEK", "NEW PLAY", "SCHEME", "CARD UPGRADE", "REMOVE ONE CARD", "CHALLENGE", "sell", "slot", "canceled", "bye", "next day", "QUARTERFINAL"]:
		if not seen.has(one):
			_bad("never saw " + one)
	for one in ["coaches", "draft", "shop", "match", "result"] + (["bracket"] if strong else []):
		if not gone_on.has(one):
			_bad("never closed the game on " + one)
	if not strong:
		await _quit_a_run()
	print("RUNS %s in %s, log %s: %s, %d decisions, %d presses, closed on %s, wrong: %d; %.1f ms a frame" % [args[0], root.size, "on" if keeps_log else "off", runs, made.size(), presses, gone_on, wrong, spent / frames])
	quit(1 if wrong else 0)


## A run's whole save as words, its keys in one order whatever made it.
func _all_of(run) -> String:
	return JSON.stringify(JSON.parse_string(JSON.stringify(run.to_save())))


func _bad(what: String) -> void:
	wrong += 1
	if wrong < 15:
		print("WRONG ", what)


# -- hands -----------------------------------------------------------------------------------


func _wait(count := 1) -> void:
	for i in count:
		var from := Time.get_ticks_usec()
		await process_frame
		spent += (Time.get_ticks_usec() - from) / 1000.0
		frames += 1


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


func _key(code: Key, letter := 0) -> void:
	var key := InputEventKey.new()
	key.keycode = code
	key.unicode = letter
	key.pressed = true
	key.device = SIMULATED
	root.push_input(key)
	await _wait()


func _page() -> Dictionary:
	return game.pages[-1]


## No waiting for a change of screens, or for the moment a second press can't count.
func _ready_to_press() -> void:
	game.changing = 0
	game._slide()
	if "quiet" in _page().screen:
		_page().screen.clock += 1


func _spot(id: Array) -> void:
	_ready_to_press()
	var screen = _page().screen
	for one in screen.spots() + screen.card_spots():
		if one.id == id:
			await _press(one.rect.get_center())
			return
	_bad("no %s on %s" % [id, _page().name])


func _on(name: String, after: String) -> void:
	if _page().name != name:
		_bad("%s after %s, not %s" % [_page().name, after, name])


# -- opening and closing the game ------------------------------------------------------------


func _open() -> void:
	game = Window_.new()
	game.set_anchors_preset(Control.PRESET_FULL_RECT)
	game.told = _told
	root.add_child(game)
	await _wait(2)
	OS.low_processor_usage_mode = false
	game.log.on = keeps_log


func _told(what: String, with: Array, run) -> void:
	made.append([what, with, _all_of(run).sha256_text()])


func _first_time() -> void:
	_on("team", "the first start")
	if _page().screen.spots().any(func(one): return one.id == ["done"]):
		_bad("DONE without a name")
	await _spot(["name"])
	for letter in "owls!":
		await _key(KEY_A, letter.unicode_at(0))
	await _spot(["color", "d9a400"])
	await _spot(["done"])
	_on("menu", "the team page")
	if [game.profile.name, game.profile.color] != ["OWLS", "d9a400"]:
		_bad("the team is %s %s" % [game.profile.name, game.profile.color])


func _new_run(level: String) -> void:
	if _page().name == "ending":
		await _spot(["menu"])
	_on("menu", "RETURN TO MENU")
	made = []
	await _spot(["new", level])
	_on("coaches", "NEW RUN")
	made.append(["begin", [game.run.number, level], ""])


## The game is closed and started again, and CONTINUE goes on exactly here.
func _close_and_go_on() -> void:
	var place := _place()
	gone_on[_page().name] = gone_on.get(_page().name, 0) + 1
	var before := _all_of(game.run)
	game.queue_free()
	await _wait(2)
	await _open()
	_on("menu", "starting again")
	await _spot(["continue"])
	if _all_of(game.run) != before:
		_bad("the run isn't the same after closing on " + str(place))
	if _place() != place:
		_bad("went on at %s, not %s" % [_place(), place])


func _place() -> Array:
	var made_: Array = [game.pages[0].name, game.pages[0].key]
	var screen = game.pages[0].screen
	if game.pages[0].name == "match":
		made_ += [screen.mode, screen.panels.map(func(one): return [one.shout, one.get("big"), one.get("note"), one.get("title"), one.answers]), screen.cards.map(func(card): return card.get("id", card.family)), screen.shown]
	return made_


func _pause_and_back() -> void:
	var before := _place()
	_ready_to_press()
	if dice.randf() < 0.5:
		await _key(KEY_ESCAPE)
	else:
		var r: Rect2 = _page().screen.top.pause_rect() if _page().name == "match" else _page().screen.pause_spot().rect
		await _press(r.get_center())
	_on("pause", "PAUSE on " + str(before[1]))
	await _spot(["keep"])
	if _place() != before:
		_bad("%s after a pause on %s" % [_place(), before])


# -- a run -----------------------------------------------------------------------------------


func _run(strong: bool, until: int) -> String:
	while game.pages[0].name != "ending" and wrong < 15:
		if Time.get_ticks_msec() > until:
			_bad("out of time in %s" % [_place().slice(0, 2)])
			return "unfinished"
		var name: String = _page().name
		_ready_to_press()
		if name != "match" and (not gone_on.has(name) or dice.randf() < 0.08):
			await _close_and_go_on()
		if name != "match" and dice.randf() < 0.1:
			await _pause_and_back()
		match name:
			"coaches": await _coaches()
			"draft": await _draft(strong)
			"shop": await _shop(strong)
			"match": await _match(strong)
			"result", "bracket":
				seen[game.run.season_view().round_name] = true
				await _spot(["next"])
			_: _bad("what is " + name)
	return game.run.ending


func _coaches() -> void:
	await _spot(["hire"])
	_on("coaches", "HIRE STAFF too early")
	for id in [["coach", 0, 1], ["coach", 1, 2], ["coach", 0, 2], ["coach", 0, 0], ["hire"]]:  # changing your mind
		await _spot(id)
	_on("draft", "HIRE STAFF")
	if game.run.team.heads != [game.run.heads[0][0], game.run.heads[1][2]]:
		_bad("hired %s" % [game.run.team.heads])


func _draft(strong: bool) -> void:
	var view: Dictionary = game.run.draft_view()
	var page = _page().screen
	if page.on != -1:
		_bad("someone is highlighted before a press")
	var best := Good.new().pick_player(view) if strong else dice.randi_range(0, 2)
	await _spot(["player", (best + 1) % 3])
	await _spot(["player", best])
	if page.on != best or game.run.draft_view().number != view.number:
		_bad("the first press on a player didn't just highlight him")
	if view.team and dice.randf() < 0.5:
		await _spot(["yours", 0])
		if page._seen() != 0:
			_bad("no card for someone you have")
		await _spot(["pause"]) if false else await _press(Vector2(3, 3))
	await _spot(["draft"])


func _shop(strong: bool) -> void:
	var run = game.run
	var give := 60 if strong else 0
	run.shop.ap += give
	made.append(["ap", [give], ""])
	_page().screen.refresh()
	var days := 6 if strong and run.week < 3 or not seen.has("BYE WEEK") and strong and run.week > 6 else 3
	for day in days:
		if strong:
			await _buy_all()
		if strong and dice.randf() < 0.7 and run.team.assistants:
			await _spot(["coach", 0])
			await _press(Vector2(3, 3))
			if _page().screen.chosen:
				_bad("a press elsewhere didn't cancel")
			await _spot(["coach", 0])
			var had: int = run.team.assistants.size()
			await _spot(["sell"])
			if run.team.assistants.size() != had - 1:
				_bad("SELL sold nobody")
			seen["sell"] = true
		if strong and run.shop.slot_price("TEAM") and run.shop.why_not_unlock("TEAM") == "":
			var slot: int = run.shop.slots.TEAM
			await _spot(["locked", "TEAM", slot])
			if run.shop.slots.TEAM != slot:
				_bad("a slot opened with one press")
			await _spot(["go"])
			if run.shop.slots.TEAM != slot + 1:
				_bad("the slot didn't open")
			seen["slot"] = true
		if run.shop.why_not_next_day() == "" and (strong or dice.randf() < 0.5):
			var was: int = run.shop.day
			await _spot(["day"])
			if run.shop.day != was + 1:
				_bad("NEXT DAY did nothing")
			seen["next day"] = true
	if dice.randf() < 0.3:
		for name in ["playbook", "depth"]:
			await _spot([name])
			_on(name, "its button")
			await _spot(["close"])
			_on("shop", "BACK")
	if run.shop.bye:
		seen["bye"] = true
	await _spot(["start"])
	_on("result" if run.news and run.news[0] == "BYE" else "match", "the shop")


func _buy_all() -> void:
	var run = game.run
	for section in ["TEAM", "PLAYBOOK"]:
		for slot in run.shop.slots[section]:
			var offer: Dictionary = run.shop_view().sections[section].offers[slot]
			if offer.bought or offer.kind == "BYE WEEK" and seen.has("bye") or offer.kind == "REMOVE ONE CARD" and seen.has(offer.kind) and dice.randf() < 0.7:
				continue
			var before := _all_of(run)
			var page = _page().screen
			await _spot(["offer", section, slot])
			if _all_of(run) != before or page.chosen != ["offer", section, slot]:
				_bad("the first press on %s didn't just select it" % offer.title)
			if offer.why:
				if page.spots().any(func(one): return one.id == ["go"]):
					_bad("BUY for what can't be had: " + offer.why)
				await _press(Vector2(3, 3))
				continue
			await _spot(["go"])
			if offer.picks_a_card:
				_on("pick", offer.kind)
				var can := []
				for play in run.shop.playbook(null, offer.kind).plays:
					can += play.cards.filter(func(one): return not one.why).map(func(one): return one.ids[0])
				if not can or not seen.has("canceled") or dice.randf() < 0.2:
					if can:
						await _spot(["card", can[0]])
					await _spot(["close"])
					_on("shop", "CANCEL")
					if _all_of(run) != before:
						_bad("a canceled pick changed something")
					seen["canceled"] = true
					continue
				await _spot(["card", can[dice.randi_range(0, can.size() - 1)]])
				await _spot(["use"])
				_on("shop", offer.kind)
			if not run.shop.offers[section][slot].bought:
				_bad("BUY didn't buy " + offer.kind)
			seen[offer.kind] = true


func _match(strong: bool) -> void:
	var screen = _page().screen
	screen.speed = 40.0
	if screen.mode == "act":
		await _wait()
		return
	while screen.clock - screen.chosen_at < 0.21:
		screen.clock += 0.3
	var rare := 0.012 if gone_on.get("match", 0) > 3 else 0.15
	if dice.randf() < rare:
		await _close_and_go_on()
		return
	if dice.randf() < 0.006:
		await _pause_and_back()
		return
	if screen.mode == "panel" and screen.panels[0].answers[0].id == "go":
		await _button("go")
		return
	var match_ = game.run.game
	var choice: Array
	if match_.phase == P.TOSS: choice = ["call_toss", [dice.randf() < 0.5]]
	elif match_.phase == P.CHOICE: choice = ["choose_ball", [dice.randf() < 0.5]]
	elif strong: choice = Careful.choose(match_)
	else: choice = load("res://tests/any_choice.gd").pick(match_, self)
	if choice[0] in ["play", "choose_scheme"]:
		var at: int = range(screen.cards.size()).filter(func(i): return screen.cards[i].get("id", screen.cards[i].family) == choice[1][0])[0]
		var where: Vector2 = screen.top.card_rect(at, screen.cards.size()).get_center()
		if touch and screen.picked != at:
			await _press(where)
		if dice.randf() < 0.01 and match_.phase == P.OFFENSE:
			await _button("book")
			_on("playbook", "PLAYBOOK in a match")
			await _spot(["close"])
			_ready_to_press()
			screen.chosen_at = screen.clock - 1
			if touch and screen.picked != at:
				await _press(where)
		await _press(where)
		return
	var id = PRESSES[choice[0]]
	await _button(id[int(choice[1][0])] if id is Array else id)


func roll() -> float:  # what any_choice asks of its dice
	return dice.randf()


func between(low: int, high: int) -> int:
	return dice.randi_range(low, high)


func _button(id: String) -> void:
	_ready_to_press()
	for one in _page().screen.buttons():
		if one.id == id:
			await _press(one.rect.get_center())
			return
	_bad("no button %s in %s" % [id, _place().slice(0, 4)])


# -- afterwards ------------------------------------------------------------------------------


## The same decisions, with no screen, no save, and no log.
func _same_without_screens(level: String) -> void:
	var run: Season = null
	for one in made:
		match one[0]:
			"begin": run = Season.begin("OWLS", "d9a400", one[1][1], one[1][0])
			"ap": run.shop.ap += one[1][0]
			_:
				run.decide(one[0], one[1])
				if _all_of(run).sha256_text() != one[2]:
					_bad("%s: without screens it is another run after %s" % [level, one.slice(0, 2)])
					return


func _quit_a_run() -> void:
	await _new_run("STANDARD")
	await _key(KEY_ESCAPE)
	await _spot(["quit"])
	await _spot(["yes"])
	_on("ask", "QUIT RUN once")
	await _spot(["yes"])
	_on("menu", "QUIT RUN twice")
	if game.saved.run or FileAccess.file_exists(game.saved.folder().path_join("run.json")):
		_bad("a run that was quit is still there")
	await _new_run("STANDARD")
	await _key(KEY_ESCAPE)
	await _spot(["menu"])
	await _spot(["new", "HARD"])
	_on("ask", "NEW RUN over a saved one")
	await _spot(["no"])
	_on("menu", "KEEP MY RUN")
	await _spot(["continue"])
	_on("coaches", "CONTINUE")
