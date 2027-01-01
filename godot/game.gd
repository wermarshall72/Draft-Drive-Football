extends Control
## The game: one saved run, and the screen for where it is. Every decision goes through decide(), so it is saved, logged, and followed by whatever
## comes next. Screens lie on a pile ("pages"): the one for the run, and over it what was opened from it (pause, playbook, ...).

const Kit = preload("res://parts/kit.gd")
const Parts = preload("res://parts/screen_parts.gd")
const Season = preload("res://rules/season.gd")
const MatchScreen = preload("res://match_screen.gd")
const Page = preload("res://screens/page.gd")
const Boxes = preload("res://screens/boxes.gd")
const Playbook = preload("res://screens/playbook.gd")
const SavedRun = preload("res://saving/saved_run.gd")
const Profile = preload("res://saving/profile.gd")
const Log = preload("res://saving/playtest_log.gd")
const PAGES := {coaches = preload("res://screens/coaches.gd"), draft = preload("res://screens/draft.gd"), shop = preload("res://screens/shop.gd"), match = MatchScreen, result = preload("res://screens/result.gd"),
	menu = preload("res://screens/menu.gd"), team = preload("res://screens/team.gd"), bracket = preload("res://screens/bracket.gd"), ending = preload("res://screens/ending.gd"), playbook = Playbook, pick = Playbook,
	depth = preload("res://screens/depth.gd"), collection = preload("res://screens/collection.gd"), pause = Boxes.Pause, settings = Boxes.Settings, ask = Boxes.Ask}
const FOLLOWS := 1.5  # seconds the window must have been made full screen, or small again, by something else before the setting follows
const CHANGE := 0.25  # seconds from one screen to the next
const NOTICE := 4.0
const DAMAGED := "YOUR SAVED RUN WAS DAMAGED AND COULDN'T BE LOADED. THE FILE WAS KEPT."
const NEWER := "YOUR SAVED RUN IS FROM A NEWER VERSION OF THE GAME. IT WAS LEFT ALONE, AND A NEW RUN CAN'T BE SAVED UNTIL YOU UPDATE."
const TEAM_DAMAGED := "YOUR TEAM AND SETTINGS WERE DAMAGED. THE FILE WAS KEPT. PLEASE SET THEM AGAIN."
const TEAM_NEWER := "YOUR TEAM AND SETTINGS ARE FROM A NEWER VERSION OF THE GAME, SO CHANGES TO THEM WON'T BE KEPT."

var saved := SavedRun.new()
var profile := Profile.new()
var log := Log.new()
var run: Season = null  # the one being played: null in the menu
var pages := []  # [{name, screen, key}, ...], the last on top
var notes := []  # what the menu says went wrong with the files
var shape := []  # Kit.shape
var changing := 0.0  # seconds left of a change of screens
var has_full_screen := not OS.has_feature("mobile")
var differs := 0.0  # seconds the window hasn't been what the setting says
var swallowed := false  # a press that only hurried a change: its release does nothing either
var notice := ""
var notice_left := 0.0
var back := Parts.new(func(p): p.turf())
var cover := Parts.new(func(p): p.turf())
var note := Parts.new(_paint_note)


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	for layer in [back, cover, note]:
		add_child(layer)
	cover.visible = false
	note.z_index = 20  # over a box too
	profile.load_file()
	log.on = profile.keeps_log
	var found := saved.load_run()
	notes = [{damaged = DAMAGED, newer = NEWER}.get(found, ""), {damaged = TEAM_DAMAGED, newer = TEAM_NEWER}.get(profile.state, "")].filter(func(words): return words != "")
	if get_viewport() == get_window():
		get_window().size_changed.connect(_fit)
		OS.low_processor_usage_mode = true  # nothing is drawn while nothing moves
		if profile.full_screen and has_full_screen:
			_fill_screen(true)
		_fit()
	else:
		lay_out(Kit.shape(size))
	to_menu()


func _fit() -> void:
	var made := Kit.shape(Vector2(get_window().size))
	if Vector2(get_window().content_scale_size) != made[0]:
		get_window().content_scale_size = Vector2i(made[0])
	lay_out(made)


func lay_out(made: Array) -> void:
	shape = made
	for layer in [back, cover, note]:
		layer.fit_to(made[0], made[1], made[2])
	for page in pages:
		page.screen.fit_to(made[0], made[1], made[2])


# -- screens ---------------------------------------------------------------------------------


## The screen for where the run is, and a key that changes when a new one is needed.
func _place() -> Array:
	match run.phase:
		Season.Phase.HEADS: return ["coaches", "coaches %d" % run.number]
		Season.Phase.DRAFT: return ["draft", "draft"]
		Season.Phase.OVER: return ["ending", "ending"]
	var when := " %d %d" % [run.week, run.playoff_round]
	if run.phase == Season.Phase.MATCH:
		var finished: bool = run.game.phase == run.Match.Phase.OVER and run.last.is_empty()
		return ["result", "result" + when] if finished else ["match", "match" + when]
	if run.news:
		return [{BYE = "result", BRACKET = "bracket"}[run.news[0]], run.news[0] + when]
	return ["shop", "shop" + when]


## Shows where the run is now. "fresh": it has just come to this by a decision, so a new week may make its entrance.
func go_on(fresh := false) -> void:
	run = saved.run if saved.run else run
	var place := _place()
	if pages.is_empty() or pages[0].key != place[1]:
		_show(place[0], place[1], {}, true)
		if fresh and place[0] == "shop" and run.shop.day == 1:
			pages[0].screen.begin()
	elif pages[0].name != "match":
		pages[0].screen.refresh()


func _show(name: String, key: String, given: Dictionary, alone: bool) -> void:
	_end_change()
	if alone:
		for page in pages:
			page.screen.hide()
			page.screen.queue_free()
		pages = []
	var screen: Control = PAGES[name].new()
	pages.append({name = name, screen = screen, key = key})
	if name == "match":
		screen.you = {name = run.name, color = run.color}
		screen.pause.connect(pause)
		screen.book.connect(open.bind("playbook"))
		screen.over.connect(func(): go_on(true))
	else:
		screen.host = self
		screen.with = given
	add_child(screen)
	screen.fit_to(shape[0], shape[1], shape[2])
	if name == "match":
		screen.open(run.game, run.team, func(what, how): return decide(what, how).events, run.last)
	_arrange()
	_change()


static func _is_box(page: Dictionary) -> bool:
	return page.name in ["pause", "settings", "ask"]


## Only the top page's time goes on. Under it, only what a box lies over is still seen.
func _arrange() -> void:
	var seen := true
	for i in range(pages.size() - 1, -1, -1):
		pages[i].screen.visible = i == pages.size() - 1 or seen and not _is_box(pages[i])
		pages[i].screen.set_process(i == pages.size() - 1)
		seen = seen and _is_box(pages[i])


func _change() -> void:
	move_child(cover, -1)
	move_child(note, -1)
	cover.visible = true
	changing = CHANGE
	_slide()


func _slide() -> void:
	var left := changing / CHANGE
	if _is_box(pages[-1]):  # it comes up over what stays
		cover.visible = false
		pages[-1].screen.modulate.a = 1 - left
		return
	cover.visible = left > 0
	cover.modulate.a = left
	pages[-1].screen.position.x = 70 * left ** 2


func _end_change() -> void:
	if changing > 0:
		changing = 0
		_slide()


## Opens a page over this one.
func open(name: String, given := {}) -> void:
	_show(name, name, given, false)


func close() -> void:
	if pages.size() < 2:
		return
	_end_change()
	var closed: Dictionary = pages.pop_back()
	closed.screen.hide()
	closed.screen.queue_free()
	_arrange()
	if pages[-1].name != "match":
		pages[-1].screen.refresh()
	if not _is_box(closed):
		_change()


func pause() -> void:
	open("pause")


func to_menu() -> void:
	log.stop()
	run = null
	if saved.run and saved.run.phase == Season.Phase.OVER:
		saved.run = null
	_show("menu", "menu", {}, true)
	if not profile.name:
		open("team")


## What went wrong, for a few seconds, over any screen.
func say(words: String) -> void:
	notice = words
	notice_left = NOTICE if words else 0.0
	note.queue_redraw()


func _paint_note(p: Parts) -> void:
	if notice_left > 0:
		var wide := Kit.width(Kit.BOLD, notice, 24) + 50
		var r := Rect2(p.safe.get_center().x - wide / 2, p.safe.end.y - 70, wide, 50)
		p.panel(r, Parts.BAD)
		Kit.text(p, Kit.BOLD, notice, r.get_center().x + 3, r.get_center().y, 24, Color.WHITE, 0)


# -- what happens to the run -----------------------------------------------------------------


## The one way anything is decided. Returns {why (it couldn't be done, or ""), events (a match's)}.
func decide(what: String, with := []) -> Dictionary:
	var before: Dictionary = log.before(run, what, with)
	var done := saved.decide(what, with)
	if done.why:
		return done
	log.after(run, what, before, done.events)
	if done.problem:
		say(done.problem)
	if pages.size() == 1:
		go_on(true)
	elif run.phase != Season.Phase.MATCH:  # a page over the shop did it, and closes itself
		pages[0].screen.refresh()
	return done


func resume() -> void:
	go_on()
	log.start(run, _window(), true)


func new_run(difficulty: String) -> void:
	var problem := saved.start(Season.begin(profile.name, profile.color, difficulty, randi()))
	if problem:
		while pages.size() > 1:
			close()
		say(problem)
		if problem == SavedRun.NEWER:
			return
	notes.erase(DAMAGED)
	go_on(true)
	log.start(run, _window())


func quit_run() -> void:
	log.quit_run()
	var problem := saved.quit()
	to_menu()
	say(problem)


func leave() -> void:
	log.stop()
	get_tree().quit()


func about_run() -> String:
	var season: Dictionary = saved.run.season_view()
	var when: String = season.round_name if season.playoff_round else "WEEK %d" % season.week if season.week else "DRAFT"
	return "%s, %d-%d, %s" % ([when] + season.record + [season.difficulty])


func set_team(name: String, color: String) -> void:
	profile.name = name
	profile.color = color
	notes.erase(TEAM_DAMAGED)
	_keep_profile()
	close()


func change_setting(which: String, on: bool) -> void:
	profile.set(which, on)
	if which == "full_screen":
		_fill_screen(on)
	_keep_profile()
	pages[-1].screen.refresh()


func _fill_screen(on: bool) -> void:
	differs = 0
	if get_viewport() == get_window() and _is_full() != on:
		get_window().mode = Window.MODE_FULLSCREEN if on else Window.MODE_WINDOWED


func _is_full() -> bool:
	return get_window().mode in [Window.MODE_FULLSCREEN, Window.MODE_EXCLUSIVE_FULLSCREEN]


## The computer's own button for it changes the setting too.
func _follow_window(delta: float) -> void:
	differs = differs + delta if has_full_screen and _is_full() != profile.full_screen else 0.0
	if differs > FOLLOWS:
		change_setting("full_screen", _is_full())


func _keep_profile() -> void:
	log.on = profile.keeps_log
	if not profile.save():
		say(TEAM_NEWER if profile.state == "newer" else "YOUR TEAM AND SETTINGS COULDN'T BE SAVED")


func _window() -> Array:
	return [get_window().size.x, get_window().size.y]


# -- every frame, and every press ------------------------------------------------------------


func _process(delta: float) -> void:
	if pages.all(func(page): return not _is_box(page)):
		log.seconds += delta
	if changing > 0:
		changing = maxf(0, changing - delta)
		_slide()
	if notice_left > 0:
		notice_left -= delta
		if notice_left <= 0:
			note.queue_redraw()
	if get_viewport() == get_window():
		_follow_window(delta)


func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch or event is InputEventMouseButton:
		if event.pressed:
			swallowed = changing > 0
		if swallowed:  # it only hurried the change
			_end_change()
			return
	pages[-1].screen.hear(event)
