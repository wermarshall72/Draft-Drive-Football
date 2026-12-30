extends "res://screens/page.gd"
## STAND-IN: a page of columns of words and buttons, for every screen without an approved look yet (stand_ins.gd). Step 4C replaces it.

const ROW := 27.0  # a line of words
const GAP := 10.0

var chosen = null  # what is picked, where a page has something to pick
var placed := []  # what columns() gave, each with its place


## [the title, the words under it]
func heading() -> Array:
	return ["", ""]


## Columns, left to right, of: a line of words {text, maybe color, tall}, a button {id, text, maybe small, gold, off, on, color}, or {space}.
func columns() -> Array:
	return []


## One button across the bottom, or {}: the way on.
func foot() -> Dictionary:
	return {}


static func _words(text: String, color := Color.WHITE, tall := 21) -> Dictionary:
	return {text = text, color = color, tall = tall}


static func _tag(one: Dictionary) -> String:  # a trigger and what it does
	return "%s: %s" % [one.when, one.line] if one.when else one.line


func _settings() -> Array:
	return [_words("SETTINGS", Parts.GOLD, 26), {id = ["log"], text = "PLAYTEST LOG: %s" % ("ON" if host.profile.keeps_log else "OFF")}]


func look() -> void:
	placed = []
	var s := p.safe
	var all := columns()
	var bottom := foot()
	var gap := 18.0
	var wide := (s.size.x - 8 - gap * (all.size() - 1)) / all.size()
	var end := s.end.y - 8
	if bottom:
		placed.append(bottom.merged({rect = Rect2(s.end.x - 8 - 440, end - 72, 440, 72)}))
		end -= 72 + GAP
	for i in all.size():
		var x := s.position.x + i * (wide + gap)
		var items := []
		for one in all[i]:
			if one.has("text") and not one.has("id"):
				for words in Parts.break_lines(Kit.BOLD, one.text, one.get("tall", 21), wide - 24):
					items.append(one.merged({text = words}, true))
			else:
				items.append(one)
		var least := items.reduce(func(sum, one): return sum + (0 if one.has("id") else 1), 0) as int
		var row := ROW if items.any(func(one): return one.has("id")) else clampf((end - s.position.y - 104) / maxi(1, least), 21, ROW)
		var words := items.reduce(func(sum, one): return sum + (0.0 if one.has("id") else one.get("space", row)), 0.0) as float
		var count := items.filter(func(one): return one.has("id")).size()
		var y := s.position.y + 84
		var tall := minf(72, (end - y - 16 - words) / maxi(1, count) - GAP)
		if end - y - 8 < words or count and tall < 36:
			Kit.problems["%s: column %d is too long" % [heading()[0], i]] = true
		if not items.is_empty():
			placed.append({back = true, rect = Rect2(x, y - 4, wide, minf(end - y + 4, words + count * (tall + GAP) + 18))})
		y += 6
		for one in items:
			var high: float = tall if one.has("id") else one.get("space", row)
			placed.append(one.merged({rect = Rect2(x + 12, y, wide - 24, high)}))
			y += high + (GAP if one.has("id") else 0.0)


func spots() -> Array:
	return ([pause_spot()] if pausable() else []) + placed.filter(func(one): return one.has("id") and not one.get("off", false))


func pausable() -> bool:
	return host.run != null


func escape() -> void:
	if pausable():
		host.pause()


func paint(p: Parts) -> void:
	p.turf()
	p.title(heading()[0], heading()[1])
	if pausable():
		p.pause_button(58 if p.phone else 66, state(["pause"]))
	for one in placed:
		if one.has("back"):
			p.section(one.rect)
		elif one.has("id"):
			if one.get("on", false):
				p.poly(p.slant(one.rect.grow(6), 8), Parts.GOLD)
			p.wide_button(one.rect, one.text, one.get("small", ""), one.get("gold", false), one.get("off", false), "", state(one.id), one.get("color", Parts.BLUE))
		elif one.has("text"):
			Kit.text(p, Kit.BOLD, one.text, one.rect.position.x + 4, one.rect.get_center().y, one.get("tall", 21), one.get("color", Color.WHITE))
