extends SceneTree
## The shop's screen without a window: every play's offer, the locked slots, and your players' cards, by mouse and by touch at every size. What is
## read here is what is really drawn.   Godot --headless --path godot --script tests/test_shop_screen.gd

const Shop = preload("res://screens/shop.gd")
const Offer = preload("res://screens/offer.gd")
const Depth = preload("res://screens/depth.gd")
const Collection = preload("res://screens/collection.gd")
const Parts = preload("res://parts/screen_parts.gd")
const Kit = preload("res://parts/kit.gd")
const Samples = preload("res://tests/samples.gd")
const Items = preload("res://rules/shop_items.gd")
const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const MatchScreen = preload("res://match_screen.gd")
const TryOut = preload("res://try_out.gd")
const SIZES := [Vector2(1280, 720), Vector2(960, 540), Vector2(2556, 1179)]

var checks := 0
var wrong := 0
var host := Host.new()


## Stands in for game.gd.
class Host:
	var run
	var screen
	func decide(what: String, with := []) -> Dictionary:
		var done: Dictionary = run.decide(what, with)
		screen.refresh()
		return done
	func open(_name: String, _with := {}) -> void: pass
	func close() -> void: pass
	func pause() -> void: pass


## Writes down whose picture is drawn, each card, and each price.
class Spy extends Parts:
	var faces := []
	var cards := []
	var prices := []
	func forget() -> void:
		for list in [faces, cards, prices]:
			list.clear()
	func head(name_: String, middle: float, chin: float, tall: float, bottom: float, edge: Rect2) -> void:
		faces.append(name_)
		super(name_, middle, chin, tall, bottom, edge)
	func face_up(r: Rect2, card: Dictionary, words := false, lit := false) -> void:
		cards.append([r, card])
		super(r, card, words, lit)
	func price(r: Rect2, words: String, can := true) -> void:
		prices.append([words, can])
		super(r, words, can)


func same(got, wanted, about: String) -> void:
	checks += 1
	if got != wanted:
		wrong += 1
		if wrong < 12:
			print("WRONG %s: %s, not %s" % [about, str(got).left(400), str(wanted).left(400)])


func _initialize() -> void:
	await plays()
	await transfers()
	for size in SIZES:
		for touch in [false, true]:
			await slots(size, touch)
			await players(size, touch)
	await other_words()
	ball()
	same(Kit.problems.keys(), [], "everything fits")
	print("SHOP SCREEN %d checks, wrong: %d" % [checks, wrong])
	quit(1 if wrong else 0)


## The words on one layer, in the order they are drawn, from its last whole drawing. Other layers may be drawn meanwhile.
func drawn(layer: Control) -> Array:
	var real: Callable = layer.paint
	var heard := []
	layer.paint = func(p):
		if p is Spy:
			p.forget()
		Kit.heard = []
		real.call(p)
		heard.assign(Kit.heard)
		Kit.heard = null
	layer.queue_redraw()
	await process_frame
	await process_frame
	layer.paint = real
	return heard


func opened(run, size: Vector2) -> Shop:
	var shop := Shop.new()
	root.add_child(shop)
	host.run = run
	host.screen = shop
	shop.host = host
	shop.fit_to.callv(Kit.shape(size))
	return shop


# -- new cards -------------------------------------------------------------------------------


## Every play with every bonus and without one, and Challenge.
func plays() -> void:
	var shop := opened(Samples.late_shop(), SIZES[0])
	for size in SIZES:
		var spy := Spy.new()
		root.add_child(spy)
		spy.fit_to.callv(Kit.shape(size))
		for name in Items.TABLE["NEW CARD"]:
			for family in ([-1] if Perks.is_special(name) else Rules.FAMILIES):
				var run = host.run
				run.shop.offers.PLAYBOOK[0] = Samples._offer("NEW CARD", name, "", family)
				run.shop.ap = 9
				shop.refresh()
				var offer: Dictionary = shop.view.sections.PLAYBOOK.offers[0]
				var at := Shop.slot_rect(Shop.places(spy), "PLAYBOOK", 0)
				spy.name = "offer %s %d" % [name, family]
				spy.paint = func(p): Offer.paint(p, at, offer, shop._face(offer), false)
				var heard := await drawn(spy)
				var about := "%s %s at %s" % [name, Rules.NAMES[family] if family >= 0 else "", size]
				var wanted := ["NEW CARD", "CHALLENGE"]
				var bonus: String = Perks.line(Perks.card_kind(name), name, family) if name else ""
				if family >= 0:
					wanted = [("NEW " if name else "BASIC ") + Rules.NAMES[family]] + Array(Rules.NAMES[family].split(" "))
					if name:
						wanted.append(name)
				same(heard.slice(0, wanted.size()), wanted, "the title, the card's name, and the bonus's: " + about)
				same(" ".join(heard.slice(wanted.size(), -2)), bonus, "what it does, or nothing: " + about)
				same(heard.slice(-2), [offer.rarity, "2 AP"], "rarity and price: " + about)
				same(spy.faces, [Parts.face_name(run.team.offense_perks[family], false)] if family >= 0 else [], "whose picture: " + about)
				same([spy.cards.size(), spy.cards[0][1].family, at.encloses(spy.cards[0][0])], [1, family, true], "one card, in its offer: " + about)
				shop.chosen = ["offer", "PLAYBOOK", 0]
				var box := " ".join(await drawn(shop.top))
				same(box, " ".join([Offer.kind(offer) if family >= 0 else name] + ([name] if name and family >= 0 else []) + ([offer.when] if offer.when else []) + ([bonus] if bonus else []) + ["BUY", "2 AP"]), "its box: " + about)
				shop.chosen = []
		spy.queue_free()
	shop.queue_free()


## A Transfer changes the picture on that position's plays, and on no other.
func transfers() -> void:
	for family in Rules.FAMILIES:
		var run = Samples.every_bonus(8)  # the basic plays, then Challenge
		run.shop.offers.PLAYBOOK.resize(3)
		run.shop.slots.PLAYBOOK = 5
		run.shop.offers.PLAYBOOK = Rules.FAMILIES.map(func(one): return Samples._offer("NEW CARD", "", "", one)) + [Samples._offer("NEW CARD", "CHALLENGE")]
		run.shop.offers.TEAM[2].family = family
		run.shop.offers.TEAM[2].player = Samples.Teams.transfer("HOME RUN" if run.team.offense_perks[family] != "HOME RUN" else "IRON MAN", false, ["power", "chance"])
		run.shop.ap = 20
		var shop := opened(run, SIZES[0])
		var faces := func(): return shop.view.sections.PLAYBOOK.offers.map(shop._face)
		var before: Array = faces.call()
		var new: String = run.shop.offers.TEAM[2].player.perk
		same(before, run.team.offense_perks.map(func(perk): return Parts.face_name(perk, false)) + [""], "the players you have")
		shop.press(["offer", "TEAM", 2])
		shop.clock += 1
		shop.press(["go"])
		before[family] = Parts.face_name(new, false)
		same(faces.call(), before, "after a Transfer at %s" % Rules.LEADS[family])
		shop.queue_free()
	await process_frame


# -- hands -----------------------------------------------------------------------------------


func point(shop: Shop, at: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = at
	shop.hear(event)


func press(shop: Shop, at: Vector2, touch: bool) -> void:
	shop.clock += 1
	if not touch:
		point(shop, at)
	for down in [true, false]:
		var event: InputEvent = InputEventScreenTouch.new() if touch else InputEventMouseButton.new()
		if not touch:
			event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		event.position = at
		shop.hear(event)
	shop.clock += 1


func spot(shop: Shop, id: Array) -> Vector2:
	for one in shop.spots() + shop.card_spots():
		if one.id == id:
			return one.rect.get_center()
	same("nothing", id, "a place to press")
	return Vector2.ZERO


# -- locked slots ----------------------------------------------------------------------------


func slots(size: Vector2, touch: bool) -> void:
	for section in Shop.SECTIONS:
		var about := "%s, %s by %s: " % [section, size, "touch" if touch else "mouse"]
		var run = Samples.first_shop()
		run.shop.ap = 3
		var shop := opened(run, size)
		same(await _slot_prices(shop, section), [["4 AP", false], ["5 AP", false]], about + "3 AP")
		press(shop, spot(shop, ["locked", section, 4]), touch)
		same([shop._shown(), shop._reason()], [["locked", section, 4], "NOT ENOUGH AP"], about + "it says why")
		same(shop.spots().any(func(one): return one.id == ["go"]), false, about + "no UNLOCK")
		press(shop, Vector2(3, 3), touch)
		run.shop.ap = 9
		shop.refresh()
		same(await _slot_prices(shop, section), [["4 AP", true], ["5 AP", false]], about + "slot 5 comes first")
		press(shop, spot(shop, ["locked", section, 5]), touch)
		same([shop._reason(), shop.spots().any(func(one): return one.id == ["go"])], ["UNLOCK SLOT 5 FIRST", false], about + "slot 6 too early")
		press(shop, Vector2(3, 3), touch)
		for slot in [4, 5]:
			press(shop, spot(shop, ["locked", section, slot]), touch)
			same([run.shop.slots[section], shop.chosen], [slot, ["locked", section, slot]], about + "the first press only asks")
			var words := " ".join(await drawn(shop.top))
			same([words.begins_with("UNLOCK SLOT %d" % (slot + 1)), words.ends_with("UNLOCK %d AP" % slot)], [true, true], about + "what it asks")
			press(shop, spot(shop, ["go"]), touch)
			same([run.shop.slots[section], run.shop.ap, run.shop.offers[section].size()], [slot + 1, 5 if slot == 4 else 0, slot + 1], about + "UNLOCK")
			same(await _slot_prices(shop, section), [["5 AP", true]] if slot == 4 else [], about + "what is left to unlock")
		shop.queue_free()


## [words, whether it looks as if it can be bought] of this section's locked slots.
func _slot_prices(shop: Shop, section: String) -> Array:
	var spy := Spy.new()
	root.add_child(spy)
	spy.fit_to(shop.size, shop.p.safe, shop.p.phone)
	spy.paint = func(p):
		for one in shop.card_spots():
			if one.id[0] == "locked" and one.id[1] == section:
				shop.paint_card(p, one.id, one.rect, false)
	await drawn(spy)
	spy.queue_free()
	return spy.prices


# -- your players ----------------------------------------------------------------------------


func players(size: Vector2, touch: bool) -> void:
	for run in [Samples.first_shop(), Samples.full()]:
		var about := "%s by %s, week %d: " % [size, "touch" if touch else "mouse", run.week]
		var shop := opened(run, size)
		for i in 8:
			await _one_player(shop, i, touch, about)
			if not touch:
				point(shop, Vector2(3, 3))
			else:
				press(shop, [Vector2(3, 3), shop._card_rect(i).get_center()][i % 2], touch)
			same([shop._shown(), shop.chosen, await drawn(shop.top)], [[], [], []], about + "closed again")
		# one box at a time, an offer's or a player's
		press(shop, spot(shop, ["offer", "TEAM", 1]), touch)
		same(shop._shown(), ["offer", "TEAM", 1], about + "an offer")
		press(shop, spot(shop, ["player", 0]), touch)
		same([shop._shown(), shop.chosen], [["player", 0], ["player", 0] if touch else []], about + "then a player")
		press(shop, spot(shop, ["offer", "TEAM", 1]), touch)
		same(shop._shown(), ["offer", "TEAM", 1], about + "then the offer again")
		# he gets an upgrade, and his card has it at once
		var offer: Dictionary = run.shop.offers.TEAM[1]
		var i: int = offer.family + 4 * int(offer.side == "defense")
		var had: Array = run.team[offer.side + "_upgrades"][offer.family].duplicate()
		press(shop, spot(shop, ["go"]), touch)
		same(run.team[offer.side + "_upgrades"][offer.family], had + [offer.name], about + "bought")
		if touch:
			press(shop, spot(shop, ["player", i]), touch)
		await _one_player(shop, i, touch, about + "after an upgrade, ")
		if touch and shop.p.phone:  # between two players, the nearer one
			press(shop, Vector2(3, 3), touch)
			press(shop, shop._player_rect(1).position + Vector2(-2, 20), touch)
			same(shop.chosen, ["player", 1], about + "the nearest")
			press(shop, shop._player_rect(4).position + Vector2(20, -2), touch)
			same(shop.chosen, ["player", 4], about + "and up and down")
		shop.queue_free()


## He is pointed at or tapped: his card, whole, over none of the eight, with exactly what the DEPTH CHART says.
func _one_player(shop: Shop, i: int, touch: bool, about: String) -> void:
	if touch:
		press(shop, spot(shop, ["player", i]), touch)
	else:
		point(shop, spot(shop, ["player", i]))
	same(shop._shown(), ["player", i], about + "player %d" % i)
	var card := shop._card_rect(i)
	same([shop.p.safe.encloses(card.grow_individual(0, 0, 8, 8)), card.size], [true, Depth.card_size(shop.p)], about + "on the screen, as large as there")
	for k in 8:
		same(card.intersects(shop._player_rect(k)), false, about + "player %d's card on player %d" % [i, k])
	var depth := Depth.new()
	root.add_child(depth)
	depth.host = host
	depth.fit_to(shop.size, shop.p.safe, shop.p.phone)
	var all := "|".join(await drawn(depth.p))
	depth.queue_free()
	var said := await drawn(shop.top)
	same([said.size() > 8, ("|" + all + "|").contains("|" + "|".join(said) + "|")], [true, true], about + "what player %d's card says: %s" % [i, said])


# -- the rest --------------------------------------------------------------------------------


func other_words() -> void:
	var screen := MatchScreen.new()
	same(screen.last_answers.map(func(one): return [one.id, one.words, one.small]), [["go", ["FINISH GAME"], ""]], "the button under the final score")
	screen.free()
	same(Collection.TABS, ["CARDS", "PLAYERS", "COACHES", "UPGRADES"], "the Collection's tabs")
	var try_out := TryOut.new()
	root.add_child(try_out)
	try_out.fit_to.callv(Kit.shape(SIZES[0]))
	try_out.tab = 4
	var heard := await drawn(try_out.page)
	same([heard.count("BASIC"), heard.filter(func(words): return "PLAIN" in words)], [try_out.team.cards.filter(func(card): return not card.effect).size(), []], "the try-out page's deck")
	try_out.queue_free()


## It flies as often and as long as before, its nose along its path, and its laces go round it.
func ball() -> void:
	var shop := opened(Samples.first_shop(), SIZES[0])
	var flying := 0
	var last := Vector2.INF
	var rolls := {}
	for i in 1600:  # 16 seconds: two flights
		shop.tick(0.01)
		if not shop.ball.visible:
			last = Vector2.INF
			continue
		flying += 1
		rolls[snappedf(sin(shop.rolled), 0.25)] = true
		if last != Vector2.INF:
			same(absf(angle_difference((shop.ball.position - last).angle(), shop.ball.rotation)) < 0.02, true, "its nose points where it goes")
		same(absf(shop.ball.rotation) < 0.5, true, "it never tumbles")
		last = shop.ball.position
	same([absi(flying - 220) <= 2, rolls.size()], [true, 9], "two flights of 1.1 seconds in 16, rolling (%d)" % flying)
	shop.queue_free()
