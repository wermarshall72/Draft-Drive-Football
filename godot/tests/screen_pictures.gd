extends SceneTree
## Pictures of the screens around the match at one size. "sheets" then puts them side by side.
##     SHOTS_TO=folder Godot --path godot --script tests/screen_pictures.gd -- 1280x720 | 960x540 | iphone-2556x1179 | sheets

const Game = preload("res://game.gd")
const Kit = preload("res://parts/kit.gd")
const Parts = preload("res://parts/screen_parts.gd")
const Samples = preload("res://tests/samples.gd")
const Offer = preload("res://screens/offer.gd")

var room := SubViewport.new()
var folder := OS.get_environment("SHOTS_TO")
var only := OS.get_environment("ONLY")  # while working on one screen: "shop"
var size_name: String
var game := Game.new()  # the real one, moved from moment to moment
var page: Parts  # for pictures that aren't of a screen
var paint := Callable()
const Shop = preload("res://screens/shop.gd")
var taken := {}


func _initialize() -> void:
	size_name = OS.get_cmdline_user_args()[0]
	var sheets := size_name == "sheets"
	if sheets:
		size_name = "1280x720"
	var numbers := size_name.trim_prefix("iphone-").split("x")
	var pixels := Vector2i(int(numbers[0]), int(numbers[1]))
	var made := Kit.shape(Vector2(pixels))
	room.msaa_2d = Viewport.MSAA_4X
	room.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	room.size_2d_override_stretch = true
	root.add_child(room)
	OS.set_environment("DRAFT_DRIVE_SAVE_FOLDER", OS.get_cache_dir().path_join("draft-drive-pictures-%d" % OS.get_process_id()))
	game.size = pixels
	room.add_child(game)
	page = Parts.new(func(p): paint.call(p) if paint.is_valid() else null)
	room.add_child(page)
	await process_frame
	game.profile.name = "OWLS"
	_fit(pixels, made[0])
	page.fit_to(made[0], made[1], made[2])
	if sheets:
		await _sheets()
	else:
		await _all()
	for problem in Kit.problems:
		print("CHECK ", size_name, " ", problem)
	print("PICTURES ", size_name, " ", taken.size())
	quit()


func _fit(pixels: Vector2i, whole: Vector2) -> void:
	room.size = pixels
	room.size_2d_override = Vector2i(whole)


func _save(name: String, how: Callable) -> void:
	if only and not name.begins_with(only):
		return
	paint = how
	page.name = name
	page.visible = how.is_valid()
	page.queue_redraw()
	await process_frame
	RenderingServer.force_draw(false)
	RenderingServer.force_draw(false)
	var image := room.get_texture().get_image()
	image.save_png(folder.path_join("%s-%s.png" % [name, size_name]) if not name.begins_with("compare") else folder.path_join(name + ".png"))
	taken[name] = image


## The screen for where this run is, with these spots pressed or pointed at, by mouse.
func _screen(name: String, run, presses := [], over := []) -> void:
	if only and not name.begins_with(only):
		return
	paint = Callable()
	game.show()
	game.saved.run = run
	game.pages[0].key = ""
	game.go_on()
	game.changing = 0
	game._slide()
	var screen = game.pages[0].screen
	screen.pointer = Vector2(-1, -1)
	for id in presses:
		screen.clock += 1
		screen.press(id)
	if screen.has_method("pointed"):
		screen.over = over
		screen.pointed()
	screen.settle()
	await _save(name, Callable())
	game.hide()


## A page opened over a run's.
func _over_page(name: String, run, which: String, given := {}) -> void:
	if only and not name.begins_with(only):
		return
	game.show()
	game.saved.run = run
	game.pages[0].key = ""
	game.go_on()
	if which == "menu":
		game.to_menu()
	else:
		game.open(which, given)
	game.changing = 0
	game._slide()
	await _save(name, Callable())
	game.hide()


func _all() -> void:
	var late := Samples.late_shop()
	await _screen("shop-1-week-1", Samples.first_shop())
	await _screen("shop-2-week-8", late)
	await _screen("shop-3-point-upgrade", late, [], ["offer", "TEAM", 1])
	await _screen("shop-4-point-transfer", late, [], ["offer", "TEAM", 2])
	await _screen("shop-5-select-coach", late, [["coach", 1]])
	await _screen("shop-6-select-upgrade", late, [["offer", "TEAM", 1]])
	await _screen("shop-7-select-transfer", late, [["offer", "TEAM", 2]])
	await _screen("shop-8-select-card", late, [["offer", "PLAYBOOK", 1]])
	await _screen("shop-9-cannot-have", late, [["offer", "TEAM", 0]])
	await _screen("shop-10-unlock", Samples.first_shop(), [["locked", "TEAM", 4]])
	await _screen("shop-11-bye-bought", Samples.bye_bought())
	if not only or only.begins_with("shop"):
		await _every_offer()
	if size_name == "1280x720":
		await _cards(late)
	await _screen("draft-1-first-pick", Samples.start(0), [["player", 0]])
	await _screen("draft-2-seventh-pick", Samples.start(6), [["player", 2]])
	await _screen("draft-3-point-drafted", Samples.start(6), [["player", 2]], ["yours", 0])
	await _screen("coaches-1-none-picked", Samples.start(-1))
	await _screen("coaches-2-both-picked", Samples.start(-1), [["coach", 0, 1], ["coach", 1, 0]])
	await _screen("result-1-win-week-1", Samples.played(1))
	await _screen("result-2-loss-week-8", Samples.played(8))
	await _screen("result-3-bye", Samples.after_bye())
	await _screen("result-4-playoffs", Samples.playoff_result())
	await _over_page("stand-in-1-menu", late, "menu")
	await _over_page("stand-in-2-team", late, "team")
	await _over_page("stand-in-3-pause", late, "pause")
	await _over_page("stand-in-4-playbook", late, "playbook")
	await _over_page("stand-in-5-pick", late, "pick", {section = "PLAYBOOK", slot = 3, offer = late.shop_view().sections.PLAYBOOK.offers[3]})
	await _over_page("stand-in-6-depth", late, "depth")
	await _screen("stand-in-7-bracket", Samples.playoffs(3, false))
	await _screen("stand-in-8-eliminated", Samples.ended(2))
	await _screen("stand-in-9-champion", Samples.ended(3))
	if size_name != "960x540":
		await _screen("match-1-your-play", Samples.first_play(), [])


func _face(view: Dictionary, offer: Dictionary) -> String:
	var shop := Shop.new()
	shop.view = view
	var face := shop._face(offer)
	shop.free()
	return face


## An offer of each rarity, bought, and out of reach, large.
func _cards(late) -> void:
	var offers := Samples.one_of_each(late)
	var card: Vector2 = Shop.places(page).offer
	var view: Dictionary = late.shop_view()
	var shown := [["COMMON", offers[0]], ["UNCOMMON", offers[1]], ["RARE", offers[2]], ["VERY RARE", offers[3]], ["BOUGHT", offers[2].merged({bought = true}, true)],
		["NOT ENOUGH AP", view.sections.TEAM.offers[3]], ["5 COACHES ALREADY", view.sections.TEAM.offers[0]]]
	var whole := Vector2(1000, 500)
	_fit(Vector2i(whole * 2), whole)
	page.fit_to(whole, Rect2(Vector2.ZERO, whole), false)
	await _save("compare-shop-cards", func(p):
		p.turf()
		for i in shown.size():
			var at := Vector2(50 + i % 4 * 235 + (117 if i > 3 else 0), 64 + i / 4 * 235)
			p.loud(shown[i][0], at.x + card.x / 2 + 4, at.y - 26, 24, Color.WHITE, 0)
			Offer.paint(p, Rect2(at, card), shown[i][1], _face(view, shown[i][1]), false))
	var made := Kit.shape(Vector2(1280, 720))
	_fit(Vector2i(1280, 720), made[0])
	page.fit_to(made[0], made[1], made[2])


## Everything the shop could ever sell, in the place of one offer, only to see that its words fit.
func _every_offer() -> void:
	var run := Samples.week(8)
	run.team.assistants.clear()
	var all := []
	for section in run.shop.offers:
		for kind in Samples.Shop.Items.ODDS[section]:
			for one in run.shop._choices(section, kind):
				if kind == "TRANSFER":
					for perk in Samples.Season.Perks.names("PERK", one.side == "defense"):
						all.append(one.merged({player = Samples.Teams.transfer(perk, one.side == "defense", ["power", "chance"])}))
				else:
					all.append(one)
	run.shop.offers.PLAYBOOK = all.slice(0, 6)
	run.shop.offers.TEAM = all
	run.shop.slots = {TEAM = all.size(), PLAYBOOK = 6}
	var view: Dictionary = run.shop_view()
	var r: Rect2 = Shop.slot_rect(Shop.places(page), "TEAM", 0)
	paint = func(p):
		for offer in view.sections.TEAM.offers:
			p.name = "every offer: %s %s" % [offer.name if offer.name else offer.kind, offer.title]
			offer.why = ""  # here only because this list is longer than a shop
			Offer.paint(p, r, offer, _face(view, offer), false)
	page.queue_redraw()
	await process_frame
	RenderingServer.force_draw(false)


## [the column titles, the pictures in each row without their size, the sizes]
const DESK := "1280x720"
const PHONE := "iphone-2556x1179"
const OLD := "../../../"  # the Python game's pictures; a name with a dot is a whole file name
const SHEETS := {
	"old-and-new": [["YOUR OLD SCREENS", "NEW"], [[OLD + "balatro/step26/dark-staff-both-picked.png", "coaches-2-both-picked", DESK], [OLD + "balatro/step30/screen-draft-qb-dark.png", "draft-1-first-pick", DESK],
		[OLD + "balatro/step32/week-8-shop.png", "shop-2-week-8", DESK], [OLD + "retro/step22/05-result-win-bright-after-1280x720.png", "result-1-win-week-1", DESK]]],
	"shop": [["WEEK 1", "WEEK 8", "SELECT A COACH"], [["shop-1-week-1", "shop-2-week-8", "shop-5-select-coach", DESK], ["shop-1-week-1", "shop-2-week-8", "shop-5-select-coach", PHONE]]],
	"shop-pointing": [["POINT AT AN UPGRADE", "POINT AT A TRANSFER"], [["shop-3-point-upgrade", "shop-4-point-transfer", DESK], ["shop-3-point-upgrade", "shop-4-point-transfer", PHONE]]],
	"draft": [["FIRST PICK", "SEVENTH PICK", "POINT AT A PLAYER"], [["draft-1-first-pick", "draft-2-seventh-pick", "draft-3-point-drafted", DESK], ["draft-1-first-pick", "draft-2-seventh-pick", "draft-3-point-drafted", PHONE]]],
	"coaches": [["NONE PICKED", "BOTH PICKED"], [["coaches-1-none-picked", "coaches-2-both-picked", DESK], ["coaches-1-none-picked", "coaches-2-both-picked", PHONE]]],
	"result": [["WIN", "LOSS"], [["result-1-win-week-1", "result-2-loss-week-8", DESK], ["result-1-win-week-1", "result-2-loss-week-8", PHONE]]]}
const CELL := Vector2(960, 540)


## The pictures already saved, side by side.
func _sheets() -> void:
	for sheet in SHEETS:
		var titles: Array = SHEETS[sheet][0]
		var cells := []
		var y := 90.0
		for row in SHEETS[sheet][1]:
			var tall := CELL.y if row[-1] == DESK else roundf(CELL.x * 1179 / 2556)
			for i in titles.size():
				var picture := Image.load_from_file(folder.path_join(row[i] if row[i].ends_with(".png") else "%s-%s.png" % [row[i], row[-1]]))
				picture.resize(int(CELL.x), int(tall), Image.INTERPOLATE_LANCZOS)
				cells.append([ImageTexture.create_from_image(picture), Vector2(20 + i * (CELL.x + 20), y)])
			y += tall + 20
		var whole := Vector2(20 + titles.size() * (CELL.x + 20), y)
		_fit(Vector2i(whole), whole)
		page.fit_to(whole, Rect2(Vector2.ZERO, whole), false)
		await _save("compare-" + sheet, func(p):
			p.draw_rect(Rect2(Vector2.ZERO, whole), Parts.BLACK)
			for i in titles.size():
				p.loud(titles[i], 20 + CELL.x / 2 + i * (CELL.x + 20), 46, 50, Parts.GOLD, 0, 0)
			for cell in cells:
				p.draw_texture(cell[0], cell[1]))
