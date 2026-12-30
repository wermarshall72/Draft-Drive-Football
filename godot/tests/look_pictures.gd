extends SceneTree
## Pictures of the picked looks of the missing screens (looks.gd), at one size; then "sheets" puts them side by side, and "moving" writes the menu's movement.
##     SHOTS_TO=folder Godot --path godot --script tests/look_pictures.gd -- 1280x720 | 960x540 | iphone-2556x1179 | sheets | moving

const Kit = preload("res://parts/kit.gd")
const Parts = preload("res://parts/screen_parts.gd")
const Looks = preload("res://tests/looks.gd")
const Samples = preload("res://tests/samples.gd")
const MatchScreen = preload("res://match_screen.gd")
const DESK := "1280x720"
const PHONE := "iphone-2556x1179"
const CELL := Vector2(960, 540)
const FRAMES := 32
## [titles, the pictures under them]
const SHEETS := {
	"main-menu": [["NO SAVED RUN", "SAVED RUN"], ["menu-new", "menu-saved"]],
	"team-page": [["BLUE", "RED"], ["team-blue", "team-red"]],
	"playbook": [["WEEK 1", "LATE", "IN A MATCH", "PICK A CARD"], ["playbook-early", "playbook-late", "playbook-match", "playbook-pick"]],
	"depth-chart": [["EARLY", "VERY FULL"], ["depth-early", "depth-late"]],
	"bracket": [["THE START", "BEFORE THE FINAL"], ["bracket-1-start", "bracket-2-final"]],
	"endings": [["CHAMPION", "FIRED", "ELIMINATED"], ["ending-champion", "ending-fired", "ending-eliminated"]],
	"pause": [["IN A MATCH", "IN THE SHOP"], ["pause-match", "pause-shop"]],
	"collection": [["PLAYS", "PLAYERS", "COACHES", "UPGRADES"], ["collection-plays", "collection-players", "collection-coaches", "collection-upgrades"]]}

var room := SubViewport.new()
var folder := OS.get_environment("SHOTS_TO")
var only := OS.get_environment("ONLY")
var size_name: String
var page: Parts
var paint := Callable()
var behind: Texture2D  # the screen a pause lies over
var count := 0


func _initialize() -> void:
	size_name = OS.get_cmdline_user_args()[0]
	room.msaa_2d = Viewport.MSAA_4X
	room.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	room.size_2d_override_stretch = true
	root.add_child(room)
	page = Parts.new(func(p): paint.call(p) if paint.is_valid() else null)
	room.add_child(page)
	await process_frame
	if size_name == "sheets":
		await _sheets()
	elif size_name == "moving":
		await _moving()
	else:
		_fit(size_name)
		await _all()
	for problem in Kit.problems:
		print("CHECK ", size_name, " ", problem)
	print("PICTURES ", size_name, " ", count)
	quit()


func _fit(size: String) -> void:
	var numbers := size.trim_prefix("iphone-").split("x")
	room.size = Vector2i(int(numbers[0]), int(numbers[1]))
	var made := Kit.shape(Vector2(room.size))
	room.size_2d_override = Vector2i(made[0])
	page.fit_to(made[0], made[1], made[2])


func _image(name: String, how: Callable) -> Image:
	paint = how
	page.name = name
	page.queue_redraw()
	await process_frame
	RenderingServer.force_draw(false)
	RenderingServer.force_draw(false)
	count += 1
	return room.get_texture().get_image()


func _save(name: String, how: Callable) -> void:
	if only and not name.begins_with(only):
		return
	(await _image(name, how)).save_png(folder.path_join("%s-%s.png" % [name, size_name]))


## Late in a run, with about as much bought as a run can hold.
static func _full() -> RefCounted:
	var run := Samples.late_shop()
	run.team.offense_upgrades.assign([["POWER", "POWER 2", "STAMINA"], ["POWER", "POWER 2", "BIG PLAY 2"], ["POWER 3", "POWER 3", "STAMINA 2", "BIG PLAY"], ["BIG PLAY 4"]])
	run.team.defense_upgrades.assign([["POWER", "SCHEME", "SCHEME"], ["TURNOVER"], ["POWER 2", "TURNOVER", "SCHEME"], ["TURNOVER 3", "POWER 4", "TURNOVER 2"]])
	for one in [[0, "WEAR DOWN"], [0, "REPEAT"], [0, "WEAR DOWN"], [1, "FRESH LEGS"], [1, "SWITCH"], [2, "COPIES"], [2, "LAST 2:00"], [2, "COPIES"], [3, "GROWS"], [3, "RED ZONE"]]:
		run.team.cards.append({id = run.shop.next_card, family = one[0], effect = one[1], upgrades = []})
		run.shop.next_card += 1
	run.team.cards[0].upgrades.append("WINDOW")
	run.team.cards[-2].upgrades.append("WINDOW")
	return run


func _all() -> void:
	var mine := {name = "OWLS", color = "2340c4", run = ""}
	var saved := mine.merged({run = "WEEK 8, 6-1, STANDARD"}, true)
	await _save("menu-new", func(p): Looks.menu(p, mine, 0.6))
	await _save("menu-saved", func(p): Looks.menu(p, saved, 0.6))
	await _save("team-blue", func(p): Looks.team(p, mine))
	await _save("team-red", func(p): Looks.team(p, {name = "RIVER RATS", color = "c92a22"}))
	var early := Samples.first_shop()
	var full := _full()
	var left: Array = full.team.cards.map(func(card): return card.id).filter(func(id): return id % 3 != 0)
	var books := {"early": {view = early.shop.playbook(), pick = ""}, "late": {view = full.shop.playbook(), pick = ""}, "match": {view = full.shop.playbook(left), pick = ""}, "pick": {view = full.shop.playbook(null, "REMOVE ONE CARD"), pick = "REMOVE ONE CARD", on = [2, 0]}}
	for one in books:
		await _save("playbook-" + one, func(p): Looks.book(p, books[one]))
	for one in [["early", early.team_view()], ["late", full.team_view()]]:
		await _save("depth-" + one[0], func(p): Looks.depth(p, one[1]))
	await _save("bracket-1-start", func(p): Looks.bracket(p, Samples.playoffs(1, false).season_view()))
	await _save("bracket-2-final", func(p): Looks.bracket(p, Samples.playoffs(3, false).season_view()))
	var won := Samples.ended(3)
	await _save("ending-champion", func(p): Looks.champion(p, {season = won.season_view(), players = won.team_view().players}))
	await _save("ending-eliminated", func(p): Looks.lost(p, Samples.ended(2).season_view()))
	await _save("ending-fired", func(p): Looks.lost(p, Samples.fired().season_view()))
	if not only or only.begins_with("pause"):
		await _pauses()
	for i in 4:
		await _save("collection-" + Looks.TABS[i].to_lower(), func(p): Looks.collection(p, i))


func _pauses() -> void:
	var game: Control = load("res://game.gd").new()
	OS.set_environment("DRAFT_DRIVE_SAVE_FOLDER", OS.get_cache_dir().path_join("draft-drive-looks-%d" % OS.get_process_id()))
	game.size = Vector2(room.size)
	room.add_child(game)
	await process_frame
	game.profile.name = "OWLS"
	for one in [["match", Samples.first_play()], ["shop", Samples.late_shop()]]:
		game.saved.run = one[1]
		game.pages[0].key = ""
		game.go_on()
		game.changing = 0
		game._slide()
		game.pages[0].screen.settle()
		game.show()
		behind = ImageTexture.create_from_image(await _image("behind", Callable()))
		game.hide()
		await _save("pause-" + one[0], func(p):
			p.draw_texture_rect(behind, Rect2(Vector2.ZERO, p.size), false)
			Looks.pause(p, {about = "WEEK 8, 6-1, STANDARD"}))
	game.queue_free()


func _sheets() -> void:
	for sheet in SHEETS:
		var made: Array = SHEETS[sheet]
		var cells := []
		var titles := []
		var y := 0.0
		for part in range(0, made.size(), 2):
			for i in made[part].size():
				titles.append([made[part][i], Vector2(20 + i * (CELL.x + 20) + CELL.x / 2, y + 46)])
			y += 90
			for size in [DESK, PHONE]:
				var tall := CELL.y if size == DESK else roundf(CELL.x * 1179 / 2556)
				for i in made[part + 1].size():
					var picture := Image.load_from_file(folder.path_join("%s-%s.png" % [made[part + 1][i], size]))
					picture.resize(int(CELL.x), int(tall), Image.INTERPOLATE_LANCZOS)
					cells.append([ImageTexture.create_from_image(picture), Vector2(20 + i * (CELL.x + 20), y)])
				y += tall + 20
		var whole := Vector2(20 + made[0].size() * (CELL.x + 20), y)
		room.size = Vector2i(whole)
		room.size_2d_override = Vector2i(whole)
		page.fit_to(whole, Rect2(Vector2.ZERO, whole), false)
		var image := await _image(sheet, func(p):
			p.draw_rect(Rect2(Vector2.ZERO, whole), Parts.BLACK)
			for one in titles:
				p.loud(one[0], one[1].x, one[1].y, 50, Parts.GOLD, 0, 0)
			for cell in cells:
				p.draw_texture(cell[0], cell[1]))
		image.save_png(folder.path_join("compare-%s.png" % sheet))


## The menu's movement, as pictures one after the other that menu-moving.html plays round and round.
func _moving() -> void:
	_fit("1280x720")
	var mine := {name = "OWLS", color = "2340c4", run = "WEEK 8, 6-1, STANDARD"}
	DirAccess.make_dir_recursive_absolute(folder.path_join("moving"))
	for i in FRAMES:
		var image := await _image("moving", func(p): Looks.menu(p, mine, i * Looks.LOOP / FRAMES))
		image.save_webp(folder.path_join("moving/%02d.webp" % i), true, 0.85)
	var file := FileAccess.open(folder.path_join("menu-moving.html"), FileAccess.WRITE)
	file.store_string("""<!doctype html><meta charset="utf-8"><title>The main menu, moving</title>
<style>body{background:#111;color:#eee;font:18px sans-serif;margin:24px}img{width:min(100%%,1280px);display:block;margin:8px 0 32px}</style>
<img id="menu">
<script>
const all = Array.from({length: %d}, (_, i) => { const one = new Image(); one.src = `moving/${String(i).padStart(2, "0")}.webp`; return one })
let at = 0
setInterval(() => { at = (at + 1) %% all.length; if (all[at].complete) document.getElementById("menu").src = all[at].src }, %d)
</script>
""" % [FRAMES, int(1000 * Looks.LOOP / FRAMES)])
