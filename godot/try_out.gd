extends Control
## The TRY-OUT page: turn any coach, stat, perk, upgrade, or special card on before a match. For testing only, and plain on
## purpose: the real screens come later. Every line on it comes from the one table (rules/perks.gd).

const Parts = preload("res://parts/parts.gd")
const Kit = preload("res://parts/kit.gd")
const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Teams = preload("res://rules/teams.gd")
const Dice = preload("res://rules/dice.gd")
const TABS := ["HEAD COACHES", "ASSISTANTS", "OFFENSE", "DEFENSE", "DECK"]
const HEADS := 2
const ASSISTANTS := 5

signal play(team: Dictionary)
signal back

var team := {}
var tab := 0
var playing := false  # a match is waiting to be gone back to
var held := -1
var pointer := Vector2(-1, -1)
var turf := Parts.new(func(p): p.turf())
var page := Parts.new(_paint)


func _init() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	add_child(turf)
	add_child(page)
	clear()


func fit_to(whole: Vector2, area: Rect2, on_phone: bool) -> void:
	size = whole
	for layer in [turf, page]:
		layer.fit_to(whole, area, on_phone)


## The team you played before any of this: average players, a perk each, no coaches.
func clear() -> void:
	team = Teams.whole(Teams.balanced().duplicate(true))
	for card in team.cards:
		card.upgrades = []


func surprise() -> void:
	team = Teams.random(Dice.new("try-out", randi()))


static func _toggle(list: Array, name: String, most: int, replace: bool) -> void:
	if name in list:
		list.erase(name)
	elif list.size() < most:
		list.append(name)
	elif replace:
		list.pop_front()
		list.append(name)


static func _after(options: Array, now):
	return options[(options.find(now) + 1) % options.size()]


# -- what is on show: every cell is {rect, title, do, and maybe label, tag, line, on, main, dim} ------------


func cells() -> Array:
	var area: Rect2 = page.safe
	var made := []
	var wide := (area.size.x - 32) / 5
	for i in 5:
		var count: String = [" %d OF %d" % [team.heads.size(), HEADS], " %d OF %d" % [team.assistants.size(), ASSISTANTS], "", "", ""][i]
		made.append({rect = Rect2(area.position.x + i * (wide + 8), area.position.y, wide, 46), title = TABS[i] + count, on = tab == i, do = func(): tab = i})
	var foot := area.end.y - 52
	made.append({rect = Rect2(area.position.x, foot, 220, 52), title = "RANDOM TEAM", do = surprise})
	made.append({rect = Rect2(area.position.x + 232, foot, 150, 52), title = "CLEAR", do = clear})
	if playing:
		made.append({rect = Rect2(area.end.x - 560, foot, 260, 52), title = "BACK TO MATCH", do = func(): back.emit()})
	made.append({rect = Rect2(area.end.x - 284, foot, 284, 52), title = "PLAY", main = true, do = func(): play.emit(team.duplicate(true))})
	var body := Rect2(area.position + Vector2(0, 56), area.size - Vector2(0, 118))
	match tab:
		0: made += _items(Perks.HEAD, Perks.names(Perks.HEAD), Perks.names(Perks.HEAD, true), team.heads, HEADS, true, body)
		1:
			var all: Array = Perks.TABLE[Perks.ASSISTANT].keys()
			made += _items(Perks.ASSISTANT, all.slice(0, 7), all.slice(7), team.assistants, ASSISTANTS, false, body)
		2: made += _players(false, body)
		3: made += _players(true, body)
		4: made += _deck(body)
	return made


func _items(kind: String, left: Array, right: Array, chosen: Array, most: int, replace: bool, body: Rect2) -> Array:
	var made := []
	var tall := body.size.y / left.size()
	for column in 2:
		var names: Array = [left, right][column]
		for i in names.size():
			var name: String = names[i]
			made.append({rect = Rect2(body.position.x + column * (body.size.x / 2 + 4), body.position.y + i * tall, body.size.x / 2 - 4, tall - 7), title = name, tag = Perks.when(kind, name),
				line = Perks.line(kind, name), on = name in chosen, dim = not replace and chosen.size() == most and name not in chosen, do = _toggle.bind(chosen, name, most, replace)})
	return made


## One row for each player: his stats, an upgrade, and his perk. Pressing one goes to its next choice.
func _players(defense: bool, body: Rect2) -> Array:
	var made := []
	var tall := body.size.y / 4
	var side := "defense" if defense else "offense"
	var chance: Array = team.takeaways if defense else team.big_play
	var power: Array = team[side]
	var stamina: Array = team[side + "_stamina"]
	var perks: Array = team[side + "_perks"]
	var upgrades: Array = team[side + "_upgrades"]
	var kind := Perks.DEFENDER if defense else Perks.PLAYER
	for family in 4:
		var upgrade: String = upgrades[family][0] if upgrades[family] else ""
		var x := body.position.x + 196
		var next := func(list: Array, options: Array): return func(): list[family] = _after(options, list[family])
		for one in [[118, "POWER", str(power[family]), power[family] != 50, next.call(power, [40, 50, 60])],
				[126, "STAMINA", str(stamina[family]), stamina[family] != 50, next.call(stamina, [40, 50, 60])],
				[150, "TAKEAWAYS" if defense else "BIG PLAY", "%+d%%" % chance[family] if chance[family] else "NORMAL", chance[family] != 0, next.call(chance, [-2, 0, 2] if defense else [-3, 0, 3])],
				[226, "UPGRADE", Perks.line(kind, upgrade) if upgrade else "NONE", upgrade != "", func():
					var picked: String = _after([""] + Perks.TABLE[kind].keys(), upgrade)
					upgrades[family] = [picked] if picked else []]]:
			made.append({rect = Rect2(x, body.position.y + family * tall, one[0], tall - 8), label = one[1], title = one[2], on = one[3], do = one[4]})
			x += one[0] + 8
		made.append({rect = Rect2(x, body.position.y + family * tall, body.end.x - x, tall - 8), title = perks[family], tag = Perks.when(Perks.PERK, perks[family]), line = Perks.line(Perks.PERK, perks[family]),
			on = true, do = next.call(perks, Perks.names(Perks.PERK, defense))})
	return made


func _deck(body: Rect2) -> Array:
	var made := []
	var wide := (body.size.x - 32) / 5
	var tall := (body.size.y - 66) / 2
	var plays: Array = team.cards.filter(Perks.is_play)
	for i in plays.size():
		var card: Dictionary = plays[i]
		var at := body.position + Vector2(i % 5 * (wide + 8), i / 5 * tall)
		made.append({rect = Rect2(at, Vector2(wide, tall - 58)), label = Rules.NAMES[card.family], color = Parts.RED, title = card.effect if card.effect else "BASIC",
			line = Perks.line(Perks.CARD, card.effect, card.family) if card.effect else "", on = card.effect != "", do = func(): card.effect = _after([""] + Perks.TABLE[Perks.CARD].keys(), card.effect)})
		made.append({rect = Rect2(at + Vector2(0, tall - 54), Vector2(wide, 44)), title = Perks.line(Perks.CARD_UPGRADE, "WINDOW"), on = not card.upgrades.is_empty(),
			do = func(): card.upgrades = [] if card.upgrades else ["WINDOW"]})
	var specials: Array = Perks.TABLE[Perks.SPECIAL].keys()
	for i in specials.size():  # none of it, then one, two, or three
		var name: String = specials[i]
		var have: int = team.cards.filter(func(card): return card.effect == name).size()
		made.append({rect = Rect2(body.position.x + i * body.size.x / specials.size(), body.end.y - 62, body.size.x / specials.size(), 56), title = name, line = "%s: %s" % [Perks.when(Perks.SPECIAL, name), Perks.line(Perks.SPECIAL, name)],
			wide = "X%d" % have, on = have > 0, do = func():
				team.cards = team.cards.filter(func(card): return card.effect != name)
				for k in (have + 1) % 4:
					team.cards.append(Teams.special(name, 100 + 10 * i + k))})
	return made


# -- painting --------------------------------------------------------------------------------


func _paint(p: Parts) -> void:
	if tab in [2, 3]:
		var body := Rect2(p.safe.position + Vector2(0, 56), p.safe.size - Vector2(0, 118))
		for family in 4:
			var r := Rect2(body.position.x, body.position.y + family * body.size.y / 4, 188, body.size.y / 4 - 8)
			p.backing(r, Parts.side_color(tab == 3))
			p.head(Parts.face_name(team.defense_perks[family] if tab == 3 else team.offense_perks[family], tab == 3), r.position.x + 126, r.end.y - 20, 66, r.end.y, r)
			p.loud((Rules.DEFENDERS if tab == 3 else Rules.LEADS)[family], r.position.x + 12, r.position.y + 22, 22)
			Kit.symbol(p, family, r.position + Vector2(34, r.size.y - 34), 36, Color.WHITE, Parts.side_color(tab == 3).darkened(0.5))
	var all := cells()
	for i in all.size():
		_cell(p, all[i], all[i].rect.has_point(pointer), i == held)


func _cell(p: Parts, cell: Dictionary, hot: bool, down: bool) -> void:
	var r: Rect2 = cell.rect
	var on: bool = cell.get("on", false)
	var main: bool = cell.get("main", false)
	var ink := Parts.BLACK if main else Color("8d97a5") if cell.get("dim", false) else Color.WHITE
	if down:
		r.position += Vector2(2, 2)
	p.poly(p.cut(r, 9), Parts.GOLD if main else Color("3a3410") if on else Parts.FACE, Parts.GOLD if on or hot else Parts.GRAY, 4 if on else 2)
	var x := r.position.x + 16
	var room := r.size.x - 28
	if cell.has("tag"):  # a coach or a perk: its name, then its trigger and what it does
		var words: Array = p.break_lines(Kit.BOLD, cell.line, 20, room - Kit.width(Kit.BOLD, cell.tag, 20) - 26)
		var tall := 26.0 + 21 * words.size()
		var y := r.get_center().y - tall / 2 + 11
		Kit.text(p, p.lean, cell.title, x, y, p.fit(cell.title, 24, room), ink)
		var tag := Kit.width(Kit.BOLD, cell.tag, 20) + 14
		p.draw_rect(Rect2(x, y + 16, tag, 20), Parts.GOLD if on else Parts.GRAY)
		Kit.text(p, Kit.BOLD, cell.tag, x + 7, y + 26, 20, Parts.BLACK if on else Color.WHITE)
		for i in words.size():
			Kit.text(p, Kit.BOLD, words[i], x + tag + 10, y + 26 + i * 21, 20, ink)
	elif cell.has("wide"):  # "wide" is how many of it
		var named := Kit.text(p, p.lean, cell.title, x, r.get_center().y, 26, ink)
		Kit.text(p, Kit.BOLD, cell.line, x + named + 20, r.get_center().y, 22, ink, -1, room - named - 20)
		Kit.text(p, p.lean, cell.wide, r.end.x - 18, r.get_center().y, 26, Parts.GOLD if on else Color.WHITE, 1)
	else:
		var lines := []  # [words, size, color], one under the other
		if cell.has("label"):
			lines.append([cell.label, 20, Parts.QUIET])
		for words in p.break_lines(p.lean, cell.title, 23, (room + 14) * 1.2):
			lines.append([words, 23, Parts.GOLD if on and not cell.has("line") else ink])
		if cell.get("line", ""):
			lines.append([cell.line, 20, ink])
		if cell.has("color"):
			p.draw_rect(Rect2(r.position + Vector2(10, 3), Vector2(r.size.x - 13, 28)), cell.color)
		for i in lines.size():
			var y := r.get_center().y + (i - (lines.size() - 1) / 2.0) * 27
			if cell.has("color"):
				y = r.position.y + 17 if i == 0 else r.position.y + 31 + (r.size.y - 31) * (i - 0.5) / (lines.size() - 1)
			p.squeeze(p.lean if lines[i][1] > 20 else Kit.BOLD, lines[i][0], r.get_center().x, y, lines[i][1], lines[i][2], room + 14)


# -- mouse and touch -------------------------------------------------------------------------


func hear(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		pointer = event.position
	elif event is InputEventScreenTouch or (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT):
		pointer = event.position
		if event.pressed:
			held = at(pointer)
		else:
			var was := held
			held = -1
			if was >= 0 and was == at(pointer):
				cells()[was].do.call()
			if event is InputEventScreenTouch:
				pointer = Vector2(-1, -1)
	elif event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE and playing:
		back.emit()
	else:
		return
	page.queue_redraw()


func at(point: Vector2) -> int:
	var all := cells()
	for i in all.size():
		if all[i].rect.has_point(point):
			return i
	return -1
