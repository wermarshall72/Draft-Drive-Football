extends SceneTree
## How smooth the game is in its real window: pictures a second while things move, the longest wait for one, and how many are drawn while nothing moves.
##     DRAFT_DRIVE_SAVE_FOLDER=folder Godot --path godot --script tests/smooth.gd      (with --disable-vsync: as many as this computer can)

const Game = preload("res://game.gd")
const Samples = preload("res://tests/samples.gd")

var game := Game.new()


func _initialize() -> void:
	assert(OS.get_environment("DRAFT_DRIVE_SAVE_FOLDER") != "", "never the real saves")
	game.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(game)
	await _pass(0.5)
	game.profile.name = "OWLS"
	if DisplayServer.window_get_vsync_mode() == DisplayServer.VSYNC_DISABLED:
		OS.low_processor_usage_mode = false
	game.saved.run = Samples.late_shop()
	game.pages[0].key = ""
	game.go_on()
	var shop = game.pages[0].screen
	shop.begin()
	await _measure("shop, a new week opening", 2.0)
	shop.open_for = 3.0
	await _measure("shop, offers rising and settling", 1.0)
	shop.open_for = 6.9
	await _measure("shop, the football", 1.0)
	shop.open_for = 1.0
	await _measure("shop, the mouse on one offer after another", 2.0, func(t):
		shop.pointer = shop.cards[int(t * 8) % shop.cards.size()].rect.get_center()
		shop._point())
	shop.pointer = Vector2(-1, -1)
	shop._point()
	await _pass(0.3)
	shop.open_for = 0.5
	await _measure("shop, nothing moving", 2.0)
	game.saved.run = Samples.first_play()
	game.go_on()
	var screen = game.pages[0].screen
	await _pass(0.5)
	await _measure("match, the mouse on one card after another", 2.0, func(t):
		screen.pointer = screen.top.card_rect(int(t * 6) % screen.cards.size(), screen.cards.size()).get_center()
		screen._pick(screen.card_at(screen.pointer)))
	screen.play(0)
	await _measure("match, a play", 1.0)
	screen.skip()
	screen._pick(-1)
	await _pass(1.5)
	await _measure("match, nothing moving", 2.0)
	quit()


func _pass(seconds: float) -> void:
	var until := Time.get_ticks_msec() + int(seconds * 1000)
	while Time.get_ticks_msec() < until:
		await process_frame


func _measure(what: String, seconds: float, each := Callable()) -> void:
	var from := Time.get_ticks_msec()
	var drawn := Engine.get_frames_drawn()
	var slowest := 0
	var last := Time.get_ticks_usec()
	while Time.get_ticks_msec() - from < seconds * 1000:
		if each.is_valid():
			each.call((Time.get_ticks_msec() - from) / 1000.0)
		await process_frame
		var now := Time.get_ticks_usec()
		slowest = maxi(slowest, now - last)
		last = now
	var count := Engine.get_frames_drawn() - drawn
	print("SMOOTH %s: %.0f pictures a second, the slowest %.0f ms" % [what, count / seconds, slowest / 1000.0])
