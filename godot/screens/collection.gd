extends "res://screens/page.gd"
## COLLECTION: everything in the game, on four tabs. What is pointed at or tapped is told about at the right: its one line from the rules, and its numbers.
## The things are drawn once (paint); pointing draws only the gold edge and what is told (paint_top).

const Perks = preload("res://rules/perks.gd")
const Items = preload("res://rules/shop_items.gd")
const Shop = preload("res://rules/shop.gd")
const Teams = preload("res://rules/teams.gd")
const TABS := ["CARDS", "PLAYERS", "COACHES", "UPGRADES"]
const SIDE := 330.0  # how wide the box at the right is
const PHOTO := 0.44  # how much of it is a picture
const SIZES := [["POWER", "POWER"], ["BIG PLAY", "BIG PLAY"], ["STAMINA", "STAMINA"], ["TURNOVER", "TURNOVER (DEFENSE)"]]  # a row of upgrades each
const REST := ["SCHEME", "CARD UPGRADE", "REMOVE ONE CARD", "TRANSFER", "BYE WEEK"]

var tab := 0
var things := []  # [{id: ["thing", kind, name or play], rect, side}]
var groups := []  # [words, area]
var told := []  # the id of the one at the right


func look() -> void:
	things = []
	groups = []
	var area := _area()
	match TABS[tab]:
		"CARDS":
			_group("THE 4 PLAYS", area, 0, 0.42, 4, Rules.FAMILIES.map(func(family): return ["PLAY", family]))
			_group("SPECIAL CARDS", area, 0.42, 0.58, 5, Items.TABLE["NEW CARD"].keys().filter(func(one): return one != "").map(func(one): return [Perks.card_kind(one), one]))
		"PLAYERS":
			for side in 2:
				_group(["OFFENSE", "DEFENSE"][side], area, side * 0.5, 0.5, 6, _named(Perks.PERK, Perks.names(Perks.PERK, side == 1)))
		"COACHES":
			_group("HEAD COACHES", area, 0, 0.54, 6, _named(Perks.HEAD, Perks.names(Perks.HEAD) + Perks.names(Perks.HEAD, true)))
			_group("ASSISTANT COACHES", area, 0.54, 0.46, 7, _named(Perks.ASSISTANT, Perks.names(Perks.ASSISTANT) + Perks.names(Perks.ASSISTANT, true)))
		"UPGRADES":
			groups.append(["PLAYER UPGRADES", Rect2(area.position, Vector2(area.size.x, area.size.y * 0.66))])
			for name in Items.TABLE.UPGRADE:
				things.append({id = ["thing", "UPGRADE", name], rect = _size_rect(_row_of(name), Items.rarity("UPGRADE", name))})
			_group("THE REST OF THE SHOP", area, 0.66, 0.34, 5, _named("REST", REST))
	if not things.any(func(one): return one.id == told):
		told = things[0].id


static func _named(kind: String, names: Array) -> Array:
	return names.map(func(name): return [kind, name])


func _area() -> Rect2:
	var y := p.safe.position.y + p.top_tall() + 14
	return Rect2(p.safe.position.x, y, p.safe.size.x - 8 - SIDE - 14, p.safe.end.y - 6 - y)


## A heading, and a grid under it, in a part of the area.
func _group(words: String, area: Rect2, from: float, part: float, across: int, all: Array) -> void:
	var r := Rect2(area.position + Vector2(0, from * area.size.y), Vector2(area.size.x, part * area.size.y - 4))
	groups.append([words, r])
	var rows := ceili(all.size() / float(across))
	var cell := Vector2((r.size.x - 20 - (across - 1) * 8) / across, (r.size.y - 38 - (rows - 1) * 7) / rows)
	for i in all.size():
		things.append({id = ["thing"] + all[i], rect = Rect2(r.position + Vector2(10 + i % across * (cell.x + 8), 32 + i / across * (cell.y + 7)), cell)})


static func _row_of(upgrade: String) -> int:
	return range(4).filter(func(i): return upgrade.begins_with(SIZES[i][0]))[0]


## The place of an upgrade's row and rarity.
func _size_rect(row: int, rarity: int) -> Rect2:
	var r: Rect2 = groups[0][1]
	var cell := Vector2((r.size.x - 20 - 150 - 32) / 4, (r.size.y - 38 - 26 - 21) / 4)
	return Rect2(r.position + Vector2(164 + rarity * (cell.x + 8), 56 + row * (cell.y + 7)), cell)


# -- pressing --------------------------------------------------------------------------------


func _tab_rect(i: int) -> Rect2:
	var x := p.safe.position.x + 300
	var each := (p.back_rect().position.x - 18 - x - 24) / 4
	return Rect2(x + i * (each + 8), p.safe.position.y, each, p.top_tall())


func spots() -> Array:
	return [{id = ["close"], rect = p.back_rect()}] + range(4).map(func(i): return {id = ["tab", i], rect = _tab_rect(i)}) + things


func pointed() -> void:
	if over and over[0] == "thing":
		told = over
	top.queue_redraw()


func press(id: Array) -> void:
	match id[0] if id else "":
		"close": host.close()
		"tab":
			tab = id[1]
			refresh()
		"thing":
			told = id
			top.queue_redraw()


func escape() -> void:
	host.close()


# -- what there is to tell -------------------------------------------------------------------


## {name, kind, when, line, defense, rows: [[words, words, color], ...]} of one thing.
static func about(kind: String, name) -> Dictionary:
	match kind:
		"PLAY":
			var play: Dictionary = Rules.PLAYS[name]
			return {name = Rules.NAMES[name], kind = "THE %s'S PLAY" % Rules.LEADS[name], when = "", defense = false, line = "%d TO %d YARDS. IT GAINS MOST AGAINST %s D." % [play.low, play.high, Rules.NAMES[Rules.OPPOSITES[name]]],
				rows = [["BIG PLAY", "%d%%" % play.big_play, Parts.BARS], ["TURNOVER", "%d%%" % play.turnover, Parts.TIRED]] + ([["INCOMPLETION", "%d%%" % play.miss, Parts.TIRED]] if play.miss else [])
					+ [["LOSS" if Rules.is_run(name) else "SACK", "%d%%" % play.loss, Parts.TIRED], ["TIME", "%d SECONDS" % play.seconds, Color.WHITE]]}
		Perks.CARD, Perks.SPECIAL:
			var line := Shop.line("NEW CARD", name)
			var other := Shop.line("NEW CARD", name, "offense", Rules.SHORT_PASS)
			if other != line:  # it says something else on a pass
				line = "ON A RUN: %s. ON A PASS: %s" % [line, other]
			return {name = name, kind = "SPECIAL CARD", when = Perks.when(kind, name), line = line, defense = false, rows = _sold("NEW CARD", name)}
		Perks.PERK:
			var defense := Perks.for_defense(Perks.PERK, name)
			var range_of := func(stat: String, transfer: bool) -> String:
				var ends := [Teams.transfer(name, defense, []), Teams.transfer(name, defense, [stat])] if transfer else [Teams.player(name, defense, [], [stat]), Teams.player(name, defense, [stat])]
				return "%d TO %d" % [ends[0][stat], ends[1][stat]]
			return {name = name, kind = "%s PLAYER" % ("DEFENSE" if defense else "OFFENSE"), when = Perks.when(Perks.PERK, name), line = Perks.line(Perks.PERK, name), defense = defense,
				rows = [["POWER", range_of.call("power", false), Color.WHITE], ["STAMINA", range_of.call("stamina", false), Color.WHITE],
					["TRANSFER POWER", range_of.call("power", true), Color.WHITE], ["TRANSFER STAMINA", range_of.call("stamina", true), Color.WHITE],
					["TRANSFERS START", "WEEK %d" % Items.UNLOCKS[Items.rarity("TRANSFER")], Color.WHITE], ["TRANSFER PRICE", "%d AP" % Items.price("TRANSFER"), Parts.GOLD]]}
		Perks.HEAD, Perks.ASSISTANT:
			var defense := Perks.for_defense(kind, name)
			return {name = name, kind = "%s COACH, %s" % [kind, "DEFENSE" if defense else "OFFENSE"], when = Perks.when(kind, name), line = Perks.line(kind, name), defense = defense,
				rows = [["PICKED", "AT THE START", Color.WHITE]] if kind == Perks.HEAD else _sold(kind, name) + [["SELLS FOR", "%d AP" % Shop.sell_price(), Color.WHITE]]}
		"UPGRADE":
			var defense: bool = not Perks.TABLE[Perks.PLAYER].has(name)
			var both: bool = not defense and Perks.TABLE[Perks.DEFENDER].has(name)
			return {name = SIZES[_row_of(name)][0], kind = "UPGRADE FOR " + ("ANY PLAYER" if both else "A DEFENSE PLAYER" if defense else "AN OFFENSE PLAYER"), when = "", line = Shop.line(kind, name, "defense" if defense else "offense"), defense = defense, rows = _sold(kind, name)}
	return {name = name, kind = "SHOP", when = "", line = Shop.line(name), defense = name == "SCHEME", rows = _sold(name, "")}


static func _sold(kind: String, name: String) -> Array:
	var rarity := Items.rarity(kind, name)
	return [["RARITY", Items.RARITIES[rarity], Parts.RARITY[Items.RARITIES[rarity]]], ["FROM", "WEEK %d" % Items.UNLOCKS[rarity], Color.WHITE], ["PRICE", "%d AP" % Items.price(kind), Parts.GOLD]]


# -- drawing ---------------------------------------------------------------------------------


func paint(p: Parts) -> void:
	p.turf()
	p.title("COLLECTION", "EVERYTHING IN THE GAME")
	p.section(_area())
	for one in groups:
		p.loud(one[0], one[1].position.x + 18, one[1].position.y + 17, 24, Parts.GOLD)
	if TABS[tab] == "UPGRADES":
		for k in 4:
			Kit.text(p, Kit.BOLD, Items.RARITIES[k], _size_rect(0, k).get_center().x, groups[0][1].position.y + 42, 21, Parts.RARITY[Items.RARITIES[k]], 0)
			var r := _size_rect(k, 0)
			p.stack([[SIZES[k][1], Kit.BOLD, 21, Color.WHITE]], Rect2(r.position.x - 150, r.position.y, 142, r.size.y), -1)
			for i in 4:
				if not things.any(func(one): return one.rect == _size_rect(k, i)):
					p.poly(p.cut(_size_rect(k, i), 8), Color(Parts.WELL, 0.6))
	for one in things:
		_thing(p, one.rect, one.id[1], one.id[2])


static func _thing(p: Parts, r: Rect2, kind: String, name) -> void:
	match kind:
		"PLAY":
			var play: Dictionary = Rules.PLAYS[name]
			var held := _cell(p, r, "", 52, Parts.RED)
			_mark(p, name, held.get_center(), held.size.y * 0.88)
			p.squeeze(Kit.BOLD, Rules.NAMES[name], r.get_center().x, r.end.y - 35, 21, Color.WHITE, r.size.x - 8)
			p.squeeze(Kit.BOLD, "%d TO %d YARDS" % [play.low, play.high], r.get_center().x, r.end.y - 13, 20, Parts.GOLD, r.size.x - 8)
		Perks.CARD, Perks.SPECIAL:
			p.poly(p.cut(r, 8), Parts.INK, Parts.RARITY[Items.RARITIES[Items.rarity("NEW CARD", name)]], 4)
			p.stack([[name, p.lean, 24, Color.WHITE], [Shop.line("NEW CARD", name, "offense", Rules.OUTSIDE_RUN), Kit.BOLD, 20, Parts.GOLD]], r.grow(-8), 0, 0.92)
		Perks.PERK:
			var defense := Perks.for_defense(kind, name)
			p.bust(Parts.face_name(name, defense), _cell(p, r, name, 27, Parts.side_color(defense)))
		Perks.HEAD: p.art(Parts.coach_art(name), _cell(p, r, name, 27, Parts.side_color(Perks.for_defense(kind, name))).grow(-2))
		Perks.ASSISTANT: p.art(Parts.assistant_art(name), _cell(p, r, name, 44, Parts.side_color(Parts.coach_defends(name))).grow(-2))
		"UPGRADE":
			p.poly(p.cut(r, 8), Parts.TILE_GRAY, Parts.RARITY[Items.RARITIES[Items.rarity(kind, name)]], 3)
			var line := Parts.number_first(about(kind, name).line)
			p.stack(([[line[0], p.lean, 28, Parts.GOLD]] if line[0] else []) + [[line[1], Kit.BOLD, 20, Color.WHITE]], r.grow(-4), 0, 0.9, 0.86)
		"REST":
			var offer := _offer(name)
			var held := _cell(p, r, Parts.KINDS[name][0], 46, Parts.kind_color(offer))
			p.offer_art(offer, PackedVector2Array([held.position, Vector2(held.end.x, held.position.y), held.end, Vector2(held.position.x, held.end.y)]), held.grow(-3), Parts.face_name("HOME RUN", false))


## A picture's place in a cell, over "low" pixels for its name.
static func _cell(p: Parts, r: Rect2, name: String, low: float, color: Color) -> Rect2:
	p.poly(p.cut(r, 8), Parts.TILE_GRAY, Color(1, 1, 1, 0.6), 2)
	var held := Rect2(r.position + Vector2(3, 3), Vector2(r.size.x - 6, r.size.y - low))
	p.draw_rect(held, Parts.flat(color))
	var words := Parts.break_lines(Kit.BOLD, name, 20, (r.size.x - 8) / 0.8)
	for i in words.size():
		p.squeeze(Kit.BOLD, words[i], r.get_center().x, (held.end.y + r.end.y) / 2 + (i - (words.size() - 1) / 2.0) * 18, 20, Color.WHITE, r.size.x - 8)
	return held


static func _offer(kind: String) -> Dictionary:
	return {kind = kind, name = "", side = "defense" if kind == "SCHEME" else "offense", family = 0}


static func _mark(p: Parts, family: int, center: Vector2, tall: float) -> void:
	p.small_card(center, tall, Parts.RED)
	Kit.symbol(p, family, center, tall * 0.5, Color.WHITE, Parts.RED.darkened(0.5))


func paint_top(p: Parts) -> void:
	p.wide_button(p.back_rect(), "BACK", "", true, false, "", state(["close"]))
	for i in 4:
		p.wide_button(_tab_rect(i), TABS[i], "", i == tab, false, "", state(["tab", i]))
	for one in things:
		if one.id == told:
			var edge := p.cut(one.rect.grow(1), 8)
			edge.append(edge[0])
			edge.append(edge[1])
			p.draw_polyline(edge, Parts.GOLD, 5)
	var area := _area()
	_tell(p, Rect2(area.end.x + 14, area.position.y, SIDE, area.size.y), told[1], told[2])


static func _tell(p: Parts, r: Rect2, kind: String, name) -> void:
	var one := about(kind, name)
	var high := r.size.y * PHOTO
	var shape := p.strip(r, 2, high)
	var art := Rect2(r.position + Vector2(8, 6), Vector2(r.size.x - 10, high - 28))
	var middle := art.get_center() + Vector2(2, 0)
	p.panel(r)
	if kind == Perks.HEAD:
		p.coach_photo(shape, art, name, true)
	elif kind == "REST":
		p.offer_art(_offer(name), shape, art, Parts.face_name("HOME RUN", false))
	else:
		p.draw_colored_polygon(shape, Parts.flat(Parts.side_color(one.defense)))
	match kind:
		"PLAY": _mark(p, name, middle, art.size.y * 0.86)
		Perks.CARD:
			p.poly(p.cut(Rect2(middle - Vector2(110, art.size.y * 0.32), Vector2(220, art.size.y * 0.64)), 10), Parts.INK, one.rows[0][2], 5)
			p.stack([[name, p.lean, 36, Color.WHITE]], Rect2(middle - Vector2(100, art.size.y * 0.3), Vector2(200, art.size.y * 0.6)))
		Perks.SPECIAL: p.special_mark(name, middle, art.size.y * 0.7)
		Perks.PERK: p.bust(Parts.face_name(name, one.defense), Rect2(art.position, Vector2(art.size.x, high - 6)))
		Perks.ASSISTANT: p.art(Parts.assistant_art(name), art)
		"UPGRADE":
			var line := Parts.number_first(one.line)
			p.loud(line[0], middle.x, middle.y, 100, Parts.GOLD, 0, 20)
	var y := r.position.y + high
	p.name_band(r, high - 24, 44, one.name, Parts.STEEL, 29)
	Kit.text(p, Kit.BOLD, one.kind, r.get_center().x + 2, y + 40, 21, Parts.QUIET, 0, r.size.x - 16)
	p.tagged_in(one, Rect2(r.position.x + 14, y + 54, r.size.x - 24, 70), 0)
	var pitch := minf(42, (r.end.y - 8 - y - 130) / one.rows.size())
	for i in one.rows.size():
		var row := Rect2(r.position.x + 12, y + 130 + i * pitch, r.size.x - 20, pitch - 5)
		p.poly(p.cut(row, 7), Parts.WELL)
		Kit.text(p, Kit.BOLD, one.rows[i][0], row.position.x + 12, row.get_center().y, 21, Parts.QUIET)
		Kit.text(p, p.lean, one.rows[i][1], row.end.x - 10, row.get_center().y, 23, one.rows[i][2], 1)
