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
	game.has_full_screen = not size_name.begins_with("iphone")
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


## A page opened over a run's, or the menu, once "then" was done to it.
func _over_page(name: String, run, which: String, given := {}, then := Callable()) -> void:
	if only and not name.begins_with(only):
		return
	game.show()
	game.saved.run = run
	game.to_menu()
	if run and which != "menu" and not given.has("on_menu"):
		game.go_on()
		game.pages[0].screen.settle()
	if which != "menu":
		game.open(which, given)
	game._end_change()
	if then.is_valid():
		then.call(game.pages[-1].screen)
	await _save(name, Callable())
	game.hide()


func _over_pages(late) -> void:
	var full := Samples.full()
	var ten := Samples.ten_cards()
	var card := func(slot: int): return {section = "PLAYBOOK", slot = slot, offer = late.shop_view().sections.PLAYBOOK.offers[slot]}  # 3: upgrade one, 4: remove one
	var press := func(family: int, i: int): return func(page): page.press(["card", page.view.plays[family].cards[i].ids[0]])
	await _over_page("menu-new", null, "menu")
	await _over_page("menu-saved", late, "menu")
	game.notes = [Game.DAMAGED, Game.TEAM_NEWER]
	await _over_page("menu-notes", null, "menu")
	game.notes = [Game.NEWER, Game.TEAM_DAMAGED]
	await _over_page("menu-notes-long", late, "menu")
	game.notes = []
	await _over_page("team-blue", null, "team")
	for one in [["red", "RIVER RATS"], ["empty", ""]]:
		await _over_page("team-" + one[0], null, "team", {}, func(page):
			page.field.text = one[1]
			page.press(["color", "c92a22"]))
	await _over_page("playbook-early", Samples.first_shop(), "playbook")
	await _over_page("playbook-late", full, "playbook")
	await _over_page("playbook-match", Samples.some_drawn(), "playbook")
	await _over_page("playbook-pick", full, "pick", card.call(4), press.call(2, 0))
	await _over_page("playbook-pick-challenge", full, "pick", card.call(4), func(page): page.press(["card", page.view.specials[0].ids[0]]))
	await _over_page("playbook-pick-upgrade", full, "pick", card.call(3), press.call(1, 1))
	await _over_page("playbook-ten", ten, "playbook")
	await _over_page("playbook-ten-scrolled", ten, "playbook", {}, func(page): page._scroll(2, 9999))
	await _over_page("playbook-ten-pick", ten, "pick", card.call(3), press.call(3, 0))
	await _over_page("depth-early", Samples.first_shop(), "depth")
	await _over_page("depth-late", full, "depth")
	await _screen("bracket-1-start", Samples.playoffs(1, false))
	await _screen("bracket-2-final", Samples.playoffs(3, false))
	await _screen("ending-champion", Samples.ended(3))
	await _screen("ending-eliminated", Samples.ended(2))
	await _screen("ending-fired", Samples.fired())
	await _over_page("pause-match", Samples.first_play(), "pause")
	await _over_page("pause-shop", late, "pause")
	await _over_page("ask", late, "menu", {}, func(page): page.press(["HARD"]); game._end_change())
	await _over_page("ask-quit", late, "pause", {}, func(page): page.press(["quit"]); game._end_change())
	await _over_page("settings", late, "settings", {on_menu = true})
	for tab in ["CARDS", "PLAYERS", "COACHES", "UPGRADES"]:
		var turn := func(page): page.press(["tab", page.TABS.find(tab)])
		await _over_page("collection-" + tab.to_lower(), null, "collection", {}, turn)
		if not only or only.begins_with("collection"):
			await _every_thing(tab, turn)
	for one in [["challenge", "CARDS", "SPECIAL CARD", "CHALLENGE"], ["long-name", "COACHES", "ASSISTANT", "FOURTH-QUARTER CONDITIONING"], ["most-stamina", "UPGRADES", "UPGRADE", "STAMINA 4"], ["player-stamina", "PLAYERS", "PERK", "BALL HAWK"]]:
		await _over_page("collection-" + one[0], null, "collection", {}, func(page): page.press(["tab", page.TABS.find(one[1])]); page.press(["thing", one[2], one[3]]))


## Everything on this tab told about, one after the other, only to see that its words fit, its name in its band too.
func _every_thing(tab: String, turn: Callable) -> void:
	game.show()
	game.open("collection")
	var screen = game.pages[-1].screen
	turn.call(screen)
	for thing in screen.things:
		screen.top.name = "%s %s" % [tab, thing.id]
		screen.press(thing.id)
		await process_frame
		RenderingServer.force_draw(false)
	game.close()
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
	await _screen("shop-12-select-challenge", late, [["offer", "PLAYBOOK", 5]])
	await _screen("shop-9-cannot-have", late, [["offer", "TEAM", 0]])
	await _screen("shop-10-unlock", Samples.first_shop(), [["locked", "TEAM", 4]])
	await _screen("shop-11-bye-bought", Samples.bye_bought())
	await _screen("shop-13-point-player", late, [], ["player", 1])
	await _screen("shop-14-point-last-player", Samples.full(), [], ["player", 7])
	await _screen("shop-15-transfer-bought", Samples.transfer_bought())
	await _screen("shop-16-slots-too-dear", Samples.poor_shop(), [["locked", "TEAM", 4]])
	await _screen("shop-17-slot-6-first", Samples.first_shop(), [["locked", "PLAYBOOK", 5]])
	await _screen("shop-18-select-basic", Samples.first_shop(), [["offer", "PLAYBOOK", 3]])
	await _screen("shop-19-every-bonus", Samples.every_bonus())
	await _screen("shop-20-long-bonuses", Samples.every_bonus(4), [["offer", "PLAYBOOK", 0]])
	await _football()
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
	await _over_pages(late)
	if size_name != "960x540":
		await _screen("match-1-your-play", Samples.first_play(), [])


## The ball's whole flight over SHOP, a piece of the real screen for each moment.
func _football() -> void:
	if only and not "shop-football".begins_with(only):
		return
	var frames := []
	for i in 12:
		await _screen("shop-football", Samples.first_shop())
		game.show()
		var screen = game.pages[0].screen
		screen.open_for = Shop.BALL.every - Shop.BALL.flight * (1 - (i + 1) / 13.0)
		screen.tick(0)
		await _save("shop-football", Callable())
		game.hide()
		var by := room.size.x / float(room.size_2d_override.x)
		frames.append(ImageTexture.create_from_image(taken["shop-football"].get_region(Rect2i(0, 0, int(330 * by), int(80 * by)))))
	await _save("shop-football", func(p):
		p.draw_rect(Rect2(Vector2.ZERO, p.size), Parts.BLACK)
		for i in 12:
			p.draw_texture_rect(frames[i], Rect2(20 + i % 3 * 420, 20 + i / 3 * 120, 410, 410 * 80 / 330.0), false))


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
	"shop-pointing": [["POINT AT AN UPGRADE", "POINT AT A TRANSFER", "POINT AT A PLAYER"], [["shop-3-point-upgrade", "shop-4-point-transfer", "shop-13-point-player", DESK], ["shop-3-point-upgrade", "shop-4-point-transfer", "shop-13-point-player", PHONE]]],
	"shop-slots": [["UNLOCK SLOT 5", "NOT ENOUGH AP", "SLOT 6 FIRST"], [["shop-10-unlock", "shop-16-slots-too-dear", "shop-17-slot-6-first", DESK], ["shop-10-unlock", "shop-16-slots-too-dear", "shop-17-slot-6-first", PHONE]]],
	"shop-plays": [["EVERY BONUS", "BEFORE THE TRANSFER", "AFTER THE TRANSFER"], [["shop-19-every-bonus", "shop-2-week-8", "shop-15-transfer-bought", DESK], ["shop-19-every-bonus", "shop-2-week-8", "shop-15-transfer-bought", PHONE]]],
	"draft": [["FIRST PICK", "SEVENTH PICK", "POINT AT A PLAYER"], [["draft-1-first-pick", "draft-2-seventh-pick", "draft-3-point-drafted", DESK], ["draft-1-first-pick", "draft-2-seventh-pick", "draft-3-point-drafted", PHONE]]],
	"coaches": [["NONE PICKED", "BOTH PICKED"], [["coaches-1-none-picked", "coaches-2-both-picked", DESK], ["coaches-1-none-picked", "coaches-2-both-picked", PHONE]]],
	"result": [["WIN", "LOSS"], [["result-1-win-week-1", "result-2-loss-week-8", DESK], ["result-1-win-week-1", "result-2-loss-week-8", PHONE]]],
	"main-menu": [["NO SAVED RUN", "SAVED RUN", "DAMAGED FILES"], [["menu-new", "menu-saved", "menu-notes", DESK], ["menu-new", "menu-saved", "menu-notes", PHONE]]],
	"team-page": [["BLUE", "RED"], [["team-blue", "team-red", DESK], ["team-blue", "team-red", PHONE]]],
	"playbook": [["LATE", "IN A MATCH", "PICK A CARD", "TEN IN A COLUMN"], [["playbook-late", "playbook-match", "playbook-pick", "playbook-ten", DESK], ["playbook-late", "playbook-match", "playbook-pick", "playbook-ten", PHONE]]],
	"depth-chart": [["EARLY", "VERY FULL"], [["depth-early", "depth-late", DESK], ["depth-early", "depth-late", PHONE]]],
	"bracket": [["THE START", "BEFORE THE FINAL"], [["bracket-1-start", "bracket-2-final", DESK], ["bracket-1-start", "bracket-2-final", PHONE]]],
	"endings": [["CHAMPION", "FIRED", "ELIMINATED"], [["ending-champion", "ending-fired", "ending-eliminated", DESK], ["ending-champion", "ending-fired", "ending-eliminated", PHONE]]],
	"boxes": [["PAUSED IN A MATCH", "SETTINGS", "A QUESTION"], [["pause-match", "settings", "ask", DESK], ["pause-match", "settings", "ask", PHONE]]],
	"collection": [["CARDS", "PLAYERS", "COACHES", "UPGRADES"], [["collection-cards", "collection-players", "collection-coaches", "collection-upgrades", DESK], ["collection-cards", "collection-players", "collection-coaches", "collection-upgrades", PHONE]]]}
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
