extends RefCounted
## Pictures only: the looks the user picked (2026-12-30) for the screens that are still stand-ins. Step 4C builds them and deletes this file. They are given the run's own views. Nothing here is
## pressed, and the game never loads it.

const Parts = preload("res://parts/screen_parts.gd")
const Kit = preload("res://parts/kit.gd")
const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Items = preload("res://rules/shop_items.gd")
const Draft = preload("res://screens/draft.gd")
const Profile = preload("res://saving/profile.gd")
const LOOP := 4.0  # seconds before the menu's movement starts over


static func _top(p: Parts) -> float:
	return 58.0 if p.phone else 66.0


static func _head(p: Parts, words: String, under: String, back := "") -> void:
	p.turf()
	p.title(words, under)
	if back:
		p.wide_button(Rect2(p.safe.end.x - 252, p.safe.position.y, 244, _top(p)), back, "", true)


## A trigger's tag and its line in the middle of an area, on as many lines as it has room for.
static func _line(p: Parts, one: Dictionary, area: Rect2, side := -1) -> void:
	if one.when:
		var most := maxi(1, int((area.size.y + 4) / 21))
		var lines := p.tagged(one.when, one.line, Rect2(area.position, Vector2(area.size.x, 0)), side, most, 21, false)
		if lines > most:
			Kit.problems["%s: no room for %s" % [p.name, one.line]] = true
		p.tagged(one.when, one.line, Rect2(area.position.x, area.get_center().y - lines * 10.5, area.size.x, lines * 21), side, most, 21)
	elif one.line:
		p.stack([[one.line, Kit.BOLD, 20, Color.WHITE]], area, side)


static func _bought(who: Dictionary) -> String:
	return ", ".join(who.upgrades.map(func(one): return one.line + (" X%d" % one.count if one.count > 1 else "")))


# -- main menu -------------------------------------------------------------------------------


static func _night(p: Parts, color: Color, t: float, ground: float, towers: Array) -> void:
	var w := p.size.x
	p.draw_rect(Rect2(Vector2.ZERO, p.size), Color("0c1118"))
	p.draw_rect(Rect2(0, ground - 330, w, 330), Color("121a24"))
	var dice := RandomNumberGenerator.new()
	dice.seed = 4
	for i in 60:
		var at := Vector2(dice.randf() * w, dice.randf() * (ground - 230)).snapped(Vector2(4, 4))
		var blink := sin(TAU * (t / LOOP * dice.randi_range(1, 3) + dice.randf()))
		p.draw_rect(Rect2(at, Vector2(4, 4)), Color(1, 1, 1, 0.35 + 0.3 * blink))
	for i in towers.size():  # the lights, kept clear of the logo
		var x: float = w * towers[i]
		var top := ground - 290.0
		p.draw_rect(Rect2(x - 5, top, 10, 160), Color("2a343f"))
		for ring in [[150.0, 0.05], [110.0, 0.07], [75.0, 0.1]]:
			p.draw_circle(Vector2(x, top), ring[0], Color(1, 0.97, 0.8, ring[1]))
		p.draw_rect(Rect2(x - 52, top - 26, 104, 52), Color("2a343f"))
		for lamp in 15:
			var on := 1.0 if (lamp + i * 7) % 15 != int(t * 15 / LOOP) else 0.75
			p.draw_rect(Rect2(x - 46 + lamp % 5 * 19, top - 21 + lamp / 5 * 15, 15, 11), Color(1, 0.96, 0.78) * Color(on, on, on))
	var stand := ground - 168.0
	p.draw_rect(Rect2(0, stand, w, 168), Color("1b232c"))
	for tier in [0, 1]:  # the crowd: heads that bob, some in your color, some in gold
		var y0: float = stand + 12 + tier * 82
		for row in 7:
			for col in int(w / 12) + 1:
				var pick := dice.randf()
				var phase := dice.randf()
				if pick > 0.8:
					continue
				var up := roundf(maxf(0, sin(TAU * (t / LOOP * 4 + phase * 0.35 + col * 0.02)))) * 4
				var shade: Color = color.lightened(0.15) if pick < 0.34 else Parts.GOLD.darkened(0.12) if pick < 0.5 else Color("c9d1d9") if pick < 0.6 else Color("55616d")
				p.draw_rect(Rect2(col * 12 + (row % 2) * 6, y0 + row * 10 - up, 6, 7), shade)
		p.draw_rect(Rect2(0, y0 + 71, w, 7), Color("0c1118"))
	for i in int(w / 118) + 1:  # flags in your color
		var at := Vector2(40 + i * 118, stand)
		p.draw_rect(Rect2(at.x, at.y - 46, 4, 48), Color("c9d1d9"))
		var top_edge := PackedVector2Array()
		var low_edge := PackedVector2Array()
		for step in 6:
			var wave := sin(TAU * (t / LOOP * 3 - step * 0.16 + i * 0.3)) * step * 1.1
			top_edge.append(at + Vector2(4 + step * 8, -46 + wave))
			low_edge.insert(0, at + Vector2(4 + step * 8, -20 + wave))
		p.draw_colored_polygon(top_edge + low_edge, color if i % 2 == 0 else Parts.GOLD)
	p.draw_rect(Rect2(0, ground - 14, w, 14), color)
	p.draw_rect(Rect2(0, ground - 4, w, 4), Color.WHITE)
	for i in 9:  # the field, going away
		p.draw_rect(Rect2(0, ground + (p.size.y - ground) * i * i / 81.0, w, (p.size.y - ground) * (2 * i + 1) / 81.0 + 1), Color("1d7434") if i % 2 else Color("19662d"))
	for i in range(-8, 9):
		p.draw_line(Vector2(w / 2 + i * w * 0.07, ground), Vector2(w / 2 + i * w * 0.2, p.size.y), Color(1, 1, 1, 0.4), 3)


## The name on two lines; on an iPhone on one, which leaves room for every button.
static func _logo(p: Parts, at: Vector2, tall: int) -> void:
	var lines := ["DRAFT DRIVE FOOTBALL"] if p.phone else ["DRAFT DRIVE", "FOOTBALL"]
	for i in lines.size():
		p.loud(lines[i], at.x, at.y + i * tall * 0.95, tall, Parts.GOLD, -1, int(tall * 0.24))
	Kit.football(p, at + Vector2(Kit.width(p.lean, lines[-1], tall) + tall * 0.7, (lines.size() - 1) * tall * 0.95), tall * 1.05, -0.2)


static func _helmet(p: Parts, center: Vector2, tall: float, color: Color) -> void:
	p.draw_set_transform(center + Vector2(0, tall * 0.44), 0, Vector2(1, 0.12))
	p.draw_circle(Vector2.ZERO, tall * 0.62, Color(0, 0, 0, 0.45))
	p.draw_set_transform(Vector2.ZERO)
	p.helmet(Rect2(center - Vector2(tall * 0.65, tall / 2), Vector2(tall * 1.3, tall)), color)


static func _levels(p: Parts, r: Rect2) -> void:
	var wide := (r.size.x - 20) / 3
	for i in 3:
		p.wide_button(Rect2(r.position.x + i * (wide + 10), r.position.y, wide, r.size.y), ["EASY", "STANDARD", "HARD"][i])


## "moment": {name, color, run ("" without one)}
static func menu(p: Parts, moment: Dictionary, t := 0.0) -> void:
	var color := Color(moment.color)
	var s := p.safe
	_night(p, color, t, p.size.y * 0.62, [0.53, 0.98] if p.phone else [0.56, 0.9])
	_logo(p, s.position + Vector2(14, 38 if p.phone else 56), 54 if p.phone else 78)
	_helmet(p, Vector2(s.end.x - (205 if p.phone else 260), s.end.y - 185), 330, color)
	var wide := 560.0
	var y := s.position.y + (82 if p.phone else 196)
	var tall := 72.0 if p.phone else 70.0
	var left := s.position.x + 8
	if moment.run:
		p.panel(Rect2(left, y, wide, tall + 42), Parts.WELL)
		p.wide_button(Rect2(left, y, wide, tall), "CONTINUE", "", true)
		Kit.text(p, Kit.BOLD, moment.run, left + wide / 2, y + tall + 22, 22, Color.WHITE, 0, wide - 20)
		y += tall + 58
	p.section(Rect2(left, y, wide + 6, tall + 48))
	p.loud("NEW RUN", left + 18, y + 19, 26, Parts.GOLD)
	_levels(p, Rect2(left + 10, y + 38, wide - 14, tall))
	y += tall + 62
	for words in ["COLLECTION", "SETTINGS", "QUIT"]:  # all as wide as CONTINUE, one under another
		p.wide_button(Rect2(left, y, wide, tall), words)
		y += tall + (10 if p.phone else 14)
	var plate := Rect2(s.end.x - 330, s.position.y + 4, 318, 74)
	p.panel(plate)
	Kit.text(p, Kit.BOLD, "YOUR TEAM", plate.position.x + 18, plate.position.y + 20, 21, Parts.QUIET)
	p.loud(moment.name, plate.position.x + 18, plate.position.y + 50, p.fit(moment.name, 34, 190), Color.WHITE)
	p.wide_button(Rect2(plate.end.x - 104, plate.position.y + 10, 94, 54), "EDIT")


# -- team page -------------------------------------------------------------------------------


static func team(p: Parts, moment: Dictionary) -> void:
	_head(p, "YOUR TEAM", "ITS NAME AND ITS COLOR")
	var s := p.safe
	var color := Color(moment.color)
	var y := s.position.y + _top(p) + 14
	var left := Rect2(s.position.x, y, 470, s.end.y - 6 - y)
	p.panel(left)
	p.draw_colored_polygon(p.strip(left, 2, left.size.y - 86), Color("1b7033"))
	for i in 5:
		p.draw_line(Vector2(left.position.x + 50 + i * 100, y + 4), Vector2(left.position.x + 46 + i * 100, left.end.y - 90), Color(1, 1, 1, 0.25), 3)
	_helmet(p, Vector2(left.get_center().x, y + (left.size.y - 86) * 0.52), minf(330, left.size.y - 130), color)
	p.name_band(left, left.size.y - 80, 58, moment.name, color, 42)
	var x := left.end.x + 22
	var right := s.end.x - 8 - x
	p.section(Rect2(x, y, right, 128))
	p.loud("NAME", x + 18, y + 22, 26, Parts.GOLD)
	Kit.text(p, Kit.BOLD, "UP TO %d LETTERS" % Profile.LONGEST, x + right - 14, y + 22, 21, Parts.QUIET, 1)
	var field := Rect2(x + 14, y + 44, right - 26, 70)
	p.poly(p.cut(field, 9), Parts.WELL, Color.WHITE, 3)
	p.loud(moment.name, field.position.x + 20, field.get_center().y, 42, Color.WHITE, -1, 0)
	p.draw_rect(Rect2(field.position.x + 30 + Kit.width(p.lean, moment.name, 42), field.position.y + 14, 5, 42), Parts.GOLD)
	y += 142
	var foot := s.end.y - 6 - 72
	p.section(Rect2(x, y, right, foot - 14 - y))
	p.loud("COLOR", x + 18, y + 22, 26, Parts.GOLD)
	var cell := Vector2((right - 26 - 50) / 6, (foot - 14 - y - 44 - 22) / 2)
	for i in 12:
		var r := Rect2(Vector2(x + 14 + i % 6 * (cell.x + 10), y + 44 + i / 6 * (cell.y + 10)), cell)
		var shade := Color(Profile.COLORS[i])
		var on: bool = Profile.COLORS[i] == moment.color
		if on:
			p.poly(p.cut(r.grow(6), 9), Parts.GOLD)
		p.poly(p.cut(r, 8), shade, Color.WHITE, 3)
	p.wide_button(Rect2(s.end.x - 8 - 320, foot, 320, 72), "DONE", "", true)


# -- playbook --------------------------------------------------------------------------------


static func _play_mark(p: Parts, family: int, center: Vector2, tall: float) -> void:
	p.small_card(center, tall, Parts.RED)
	Kit.symbol(p, family, center, tall * 0.5, Color.WHITE, Parts.RED.darkened(0.5))


static func _scheme(p: Parts, r: Rect2, scheme: Dictionary) -> void:
	p.poly(p.cut(r, 8), Parts.flat(Parts.BLUE), Color(1, 1, 1, 0.6), 2)
	Kit.shield(p, scheme.family, Vector2(r.position.x + 32, r.get_center().y), minf(46, r.size.y - 10), Parts.BLUE, Color.WHITE)
	var x := r.position.x + 64
	var words: String = "NO UPGRADES" if not scheme.count else scheme.line if scheme.count == 1 else "%s  X%d" % [scheme.line, scheme.count]
	p.stack([[scheme.name, Kit.BOLD, 21, Color.WHITE], [words, Kit.BOLD, 20, Parts.GOLD if scheme.count else Parts.QUIET]], Rect2(x, r.position.y, r.end.x - x - 6, r.size.y), -1, 0.9)


static func _book_head(p: Parts, view: Dictionary, pick: String) -> void:
	var left: int = view.plays.reduce(func(sum, play): return sum + play.cards.reduce(func(all, one): return all + one.left, 0), 0)
	_head(p, pick if pick else "PLAYBOOK", "PICK 1 OF YOUR %d CARDS" % view.count if pick else "%d CARDS%s" % [view.count, ", %d LEFT TO DRAW" % left if left >= 0 else ""], "" if pick else "BACK")
	if pick:
		p.wide_button(Rect2(p.safe.end.x - 540, p.safe.position.y, 200, _top(p)), "CANCEL")
		p.wide_button(Rect2(p.safe.end.x - 326, p.safe.position.y, 318, _top(p)), "REMOVE IT" if pick == "REMOVE ONE CARD" else "UPGRADE IT", "%d AP" % Items.price(pick), true)


## "moment": {view (playbook), pick (the offer's kind, or ""), on ([play, card] picked)}. Four columns, equal cards as one row with how many.
static func book(p: Parts, moment: Dictionary) -> void:
	var view: Dictionary = moment.view
	_book_head(p, view, moment.pick)
	var s := p.safe
	var y := s.position.y + _top(p) + 14
	var wide := (s.size.x - 8 - 30) / 4
	var foot := 0.0 if moment.pick else 62.0
	for family in 4:
		var play: Dictionary = view.plays[family]
		var area := Rect2(s.position.x + family * (wide + 10), y, wide, s.end.y - 6 - y)
		p.section(area)
		p.draw_colored_polygon(p.strip(area, 0, 46), Parts.RED)
		Kit.symbol(p, family, Vector2(area.position.x + 34, y + 23), 30, Color.WHITE, Parts.RED.darkened(0.5))
		p.loud(play.name, area.position.x + 60, y + 23, p.fit(play.name, 26, wide - 110), Color.WHITE, -1, 6)
		p.loud("X%d" % play.cards.reduce(func(sum, one): return sum + one.count, 0), area.end.x - 6, y + 23, 27, Parts.GOLD, 1, 6)
		var room := area.size.y - 46 - 14 - foot - (8 if foot else 0)
		var tall := minf(92, room / maxi(1, play.cards.size()) - 7)
		for i in play.cards.size():
			var one: Dictionary = play.cards[i]
			var r := Rect2(area.position.x + 8, y + 54 + i * (tall + 7), wide - 16, tall)
			var on: bool = moment.get("on", []) == [family, i]
			var none: bool = one.left == 0
			p.poly(p.cut(r, 8), Parts.GOLD if on else Parts.WELL if none else Parts.TILE_GRAY, Color.WHITE if on else Color(1, 1, 1, 0.2 if none else 0.6), 4 if on else 2)
			var ink := Parts.BLACK if on else Color("8d97a0") if none else Color.WHITE
			Kit.text(p, p.lean, "%dX" % one.count, r.position.x + 12, r.get_center().y, 27, Parts.BLACK if on else ink if none else Parts.GOLD)
			var words := Rect2(r.position.x + 58, r.position.y + 2, r.size.x - 62 - (56 if one.left >= 0 else 0), r.size.y - 4)
			var lines := [[one.effect if one.effect else "PLAIN", Kit.BOLD, 21, ink]]
			if one.line:
				lines.append([one.line, Kit.BOLD, 20, ink if on or none else Parts.QUIET])
			if one.upgraded:
				lines.append([one.upgrade, Kit.BOLD, 20, ink if on else Parts.BARS])
			if tall < 60 and lines.size() > 2:
				lines = [[lines[0][0] + "  +1 YARD", Kit.BOLD, 20, ink], lines[1]]
			p.stack(lines, words, -1, 0.84 if tall < 60 or p.phone else 0.92, 0.9)
			if one.left >= 0:
				p.loud(str(one.left), r.end.x - 28, r.get_center().y - 9, 27, ink, 0, 0)
				Kit.text(p, Kit.BOLD, "LEFT", r.end.x - 28, r.get_center().y + 14, 20, ink, 0)
		if foot:
			_scheme(p, Rect2(area.position.x + 8, area.end.y - foot - 6, wide - 16, foot), view.schemes[family])


# -- depth chart -----------------------------------------------------------------------------


static func _mini_stats(p: Parts, r: Rect2, who: Dictionary, tall: float) -> void:
	for i in 3:
		var one: Array = who.stats[i]
		var row := Rect2(r.position.x, r.position.y + i * tall, r.size.x, tall - 3)
		p.draw_rect(row, Parts.WELL)
		Kit.text(p, Kit.BOLD, one[0], row.position.x + 7, row.get_center().y, 20, Parts.QUIET)
		Kit.text(p, Kit.BOLD, one[1], row.end.x - (24 if one[2] else 7), row.get_center().y, 21, Color.WHITE, 1)
		if one[2]:
			p.arrow(Vector2(row.end.x - 12, row.get_center().y), 12, one[2] > 0, Parts.BARS if one[2] > 0 else Parts.TIRED)


## The old page's shape: head coaches at the left, your eight in two rows of cards, assistants along the bottom.
static func depth(p: Parts, view: Dictionary) -> void:
	_head(p, "DEPTH CHART", "EVERYONE YOU HAVE", "BACK")
	var s := p.safe
	var y := s.position.y + _top(p) + 12
	var strip := 66.0 if p.phone else 78.0
	var end := s.end.y - 6 - strip - 32
	var staff := 190.0
	for i in 2:
		var tall := (end - y - 10) / 2
		var r := Rect2(s.position.x, y + i * (tall + 10), staff, tall)
		p.panel(r)
		p.coach_photo(p.strip(r, 2, tall - 92), Rect2(r.position + Vector2(8, 6), Vector2(staff - 10, tall - 98)), view.heads[i].name, true)
		p.name_band(r, tall - 108, 34, view.heads[i].name, Parts.side_color(i == 1), 25)
		_line(p, view.heads[i], Rect2(r.position.x + 8, r.end.y - 70, staff - 14, 64), 0)
	var wide := (s.end.x - 8 - s.position.x - staff - 14 - 30) / 4
	var tall_ := (end - y - 10) / 2
	for i in 8:
		var who: Dictionary = view.players[i]
		var r := Rect2(s.position.x + staff + 14 + i % 4 * (wide + 10), y + i / 4 * (tall_ + 10), wide, tall_)
		p.panel(r)
		var defense := i > 3
		var photo := 52.0 if p.phone else 74.0
		p.draw_colored_polygon(p.strip(r, 2, photo, 0, 0.36), Parts.flat(Parts.side_color(defense)))
		p.bust(Parts.face_name(who.perk, defense), Rect2(r.position + Vector2(10, 3), Vector2(wide * 0.36 - 6, photo - 3)))
		var name_at := r.position.x + wide * 0.68
		if p.phone:
			p.squeeze(p.lean, who.perk, name_at, r.position.y + 18, 23, Color.WHITE, wide * 0.6)
			Kit.text(p, Kit.BOLD, who.position, name_at, r.position.y + 40, 21, Parts.QUIET, 0)
		else:
			p.stack([[who.perk, p.lean, 24, Color.WHITE], [who.position, Kit.BOLD, 21, Parts.QUIET]], Rect2(r.position.x + wide * 0.38, r.position.y + 2, wide * 0.6, photo - 2))
		var row := 22.0 if p.phone else 25.0
		_mini_stats(p, Rect2(r.position.x + 7, r.position.y + photo + 2, wide - 12, 0), who, row)
		var from := r.position.y + photo + 3 * row + 2
		var bought := _bought(who)
		var low := 42.0 if bought else 0.0
		_line(p, who, Rect2(r.position.x + 8, from, wide - 14, r.end.y - from - low - 2), 0)
		if bought:
			p.draw_colored_polygon(p.strip(r, r.size.y - low - 1, r.size.y - 3), Parts.GOLD)
			p.stack([[bought, Kit.BOLD, 20, Parts.BLACK]], Rect2(r.position.x + 7, r.end.y - low - 1, wide - 12, low), 0, 0.8, 0.88)
	_assistants(p, Rect2(s.position.x, end + 32, s.size.x - 8, strip), view)


static func _assistants(p: Parts, area: Rect2, view: Dictionary) -> void:
	var wide := (area.size.x - 32) / 5
	var tab := Rect2(area.position.x + 6, area.position.y - 25, wide - 6, 26)  # the shop's tab
	p.poly(p.slant(tab, 5), Parts.PLUM, Color.WHITE, 3)
	Kit.text(p, Kit.BOLD, "ASSISTANT COACHES", tab.get_center().x + 2, tab.get_center().y - 1, 21, Color.WHITE, 0, tab.size.x)
	for i in Items.MOST_COACHES:
		var r := Rect2(area.position.x + i * (wide + 8), area.position.y, wide, area.size.y)
		if i >= view.coaches.size():
			p.poly(p.cut(r, 8), Color(Parts.WELL, 0.55), Color(1, 1, 1, 0.14), 2)
			Kit.text(p, Kit.BOLD, "OPEN SPOT", r.get_center().x, r.get_center().y, 21, Color("8d97a0"), 0)
			continue
		var one: Dictionary = view.coaches[i]
		p.poly(p.cut(r, 8), Parts.TILE_GRAY, Color(1, 1, 1, 0.6), 2)
		var photo := Rect2(r.position + Vector2(2, 2), Vector2(42, r.size.y - 4))
		p.draw_rect(photo, Parts.flat(Parts.side_color(Parts.coach_defends(one.name))))
		p.art(Parts.assistant_art(one.name), photo.grow(-3))
		p.squeeze(Kit.BOLD, one.name, (photo.end.x + r.end.x) / 2 + 2, r.position.y + 13, 20, Color.WHITE, r.end.x - photo.end.x - 8)
		_line(p, one, Rect2(photo.end.x + 7, r.position.y + 24, r.end.x - photo.end.x - 11, r.size.y - 26))


# -- bracket ---------------------------------------------------------------------------------


static func _trophy(p: Parts, middle: Vector2, tall: float) -> void:
	var gold := Parts.GOLD
	var dark := Color("b98a00")
	var u := tall / 20.0
	var bar := func(x: float, y: float, w: float, h: float, color: Color): p.draw_rect(Rect2(middle + Vector2(x, y - 10) * u, Vector2(w, h) * u), color)
	for grow in [0.8, 0.0]:
		for one in [[-6, 0, 12, 8], [-5, 8, 10, 2], [-3.5, 10, 7, 1.5], [-1.2, 11, 2.4, 4], [-3, 15, 6, 2], [-5, 17, 10, 3], [-9, 1, 3, 1.5], [6, 1, 3, 1.5], [-9, 1, 1.5, 6], [7.5, 1, 1.5, 6], [-9, 6, 4, 1.5], [5, 6, 4, 1.5]]:
			bar.call(one[0] - grow, one[1] - grow, one[2] + 2 * grow, one[3] + 2 * grow, Parts.BLACK if grow else gold)
	bar.call(3, 0, 3, 8, dark)
	bar.call(-4.5, 1, 1.5, 6, Color("fff3a0"))
	bar.call(-5, 17, 10, 1, dark)


static func bracket(p: Parts, season: Dictionary) -> void:
	p.turf()
	var words: String = season.round_name
	p.top_row(_top(p), "PLAYOFFS", "LOSE AND YOU ARE OUT", Parts.stop(season), season, words)
	var s := p.safe
	var y := s.position.y + _top(p) + 14
	var area := Rect2(s.position.x, y, s.size.x - 8, s.end.y - 6 - 72 - 14 - y)
	p.panel(area)
	var wide := (area.size.x - 40) / 3.72
	var gap := (area.size.x - 40 - 3 * wide - wide * 0.62) / 3
	var spots := []
	for i in 3:
		var x := area.position.x + 18 + i * (wide + gap)
		p.loud(["QUARTERFINAL", "SEMIFINAL", "CHAMPIONSHIP"][i], x + 6, y + 22, 25, Parts.GOLD if season.playoff_round == i + 1 else Color.WHITE)
		var count := 4 >> i
		var step := (area.size.y - 48) / count
		var games: Array = season.bracket[i] if i < season.bracket.size() else []
		var here := []
		for at in count:
			var tall := minf(84, (area.size.y - 48) / 4 - 10)
			var r := Rect2(x, y + 42 + (at + 0.5) * step - tall / 2, wide, tall)
			here.append(r)
			if i:
				for from in [spots[i - 1][at * 2], spots[i - 1][at * 2 + 1]]:
					var bend := r.position.x - gap / 2
					p.draw_polyline(PackedVector2Array([Vector2(from.end.x + 3, from.get_center().y), Vector2(bend, from.get_center().y), Vector2(bend, r.get_center().y), Vector2(r.position.x, r.get_center().y)]), Color("8d9aa5"), 4)
			var game: Array = games[at] if at < games.size() else []
			var mine := game.any(func(one): return one.you)
			var next: bool = mine and i + 1 == season.playoff_round
			if next:
				p.poly(p.cut(r.grow(6), 9), Parts.GOLD)
			p.poly(p.cut(r, 8), Parts.WELL, Color(1, 1, 1, 0.6), 2)
			for k in 2:
				var line := Rect2(r.position.x + 3, r.position.y + 3 + k * (tall - 6) / 2, wide - 6, (tall - 6) / 2)
				if not game:
					Kit.text(p, Kit.BOLD, "TO BE PLAYED", line.get_center().x, line.get_center().y, 20, Color("8d97a0"), 0)
					continue
				var one: Dictionary = game[k]
				var played := game.any(func(who): return who.won)
				var ink := Color("8d97a0") if played and not one.won else Color.WHITE
				if one.you:
					p.draw_rect(line, Color(one.color).darkened(0.25))
				p.helmet(Rect2(line.position + Vector2(34, 2), Vector2(44, line.size.y - 4)), Color(one.color) if not played or one.won else Color(one.color).lerp(Parts.WELL, 0.6))
				Kit.text(p, p.lean, str(one.seed), line.position.x + 19, line.get_center().y, 23, Parts.GOLD if not played or one.won else ink, 0)
				p.squeeze(Kit.BOLD, one.name, line.position.x + 84 + (wide - 130) / 2, line.get_center().y, 22, ink, wide - 134)
				if one.won:
					p.poly(p.cut(Rect2(line.end.x - 36, line.get_center().y - 11, 30, 22), 5), Parts.GOOD)
					Kit.text(p, Kit.BOLD, "W", line.end.x - 21, line.get_center().y, 20, Color.WHITE, 0)
		spots.append(here)
	var last: Rect2 = spots[2][0]
	var cup := Vector2(area.end.x - wide * 0.31 - 8, last.get_center().y)
	p.draw_line(Vector2(last.end.x + 3, cup.y), Vector2(cup.x - 70, cup.y), Color("8d9aa5"), 4)
	_trophy(p, cup - Vector2(0, 14), 150)
	Kit.text(p, p.lean, "CHAMPION", cup.x, cup.y + 88, 24, Parts.GOLD, 0)
	p.wide_button(Rect2(s.end.x - 8 - 540, s.end.y - 78, 540, 72), "GO TO THE %s SHOP" % words, "", true)


# -- endings ---------------------------------------------------------------------------------


static func _ending_buttons(p: Parts) -> void:
	var s := p.safe
	p.wide_button(Rect2(s.end.x - 8 - 400, s.end.y - 78, 400, 72), "NEW RUN", "", true)
	p.wide_button(Rect2(s.position.x, s.end.y - 78, 300, 72), "MENU")


## "moment": {season, players, t (for the paper in the air)}
static func champion(p: Parts, moment: Dictionary) -> void:
	var season: Dictionary = moment.season
	var s := p.safe
	var color := Color(season.color)
	p.turf()
	for i in 14:  # light from behind the trophy
		var a := TAU * i / 14 + 0.1
		var from := Vector2(p.size.x / 2, p.size.y * 0.42)
		p.draw_colored_polygon(PackedVector2Array([from, from + Vector2.from_angle(a) * 1200, from + Vector2.from_angle(a + TAU / 28) * 1200]), Color(1, 0.84, 0.04, 0.09))
	var dice := RandomNumberGenerator.new()
	dice.seed = 8
	for i in 130:
		p.draw_set_transform(Vector2(dice.randf() * p.size.x, dice.randf() * p.size.y), dice.randf() * TAU)
		p.draw_rect(Rect2(-7, -4, 14, 8), [Parts.GOLD, color.lightened(0.2), Color.WHITE][i % 3])
	p.draw_set_transform(Vector2.ZERO)
	var middle := p.size.x / 2
	p.loud("CHAMPIONS!", middle, s.position.y + (42 if p.phone else 50), 88 if p.phone else 104, Parts.GOLD, 0, 24)
	var row := 150.0 if p.phone else 176.0
	var bottom := s.end.y - 78 - 16
	var y := s.position.y + (96 if p.phone else 116)
	var tall := bottom - row - 14 - y
	_trophy(p, Vector2(middle, y + tall / 2), tall)
	for side in 2:
		var r := Rect2(s.position.x if side == 0 else middle + 150, y + 8, middle - 150 - s.position.x if side == 0 else s.end.x - 8 - middle - 150, tall - 14)
		p.panel(r)
		if side == 0:
			p.helmet(Rect2(r.position + Vector2(16, 10), Vector2(170, r.size.y - 20)), color)
			var x := r.position.x + 196
			p.loud(season.name, x, r.position.y + r.size.y * 0.3, p.fit(season.name, 44, r.end.x - x - 10), Color.WHITE)
			Kit.text(p, Kit.BOLD, "SEASON", x, r.position.y + r.size.y * 0.6, 22, Parts.QUIET)
			p.loud("%d-%d" % season.record, x + 80, r.position.y + r.size.y * 0.6, 30, Color.WHITE, -1, 0)
			Kit.text(p, Kit.BOLD, "PLAYOFFS", x, r.position.y + r.size.y * 0.82, 22, Parts.QUIET)
			p.loud("3-0", x + 96, r.position.y + r.size.y * 0.82, 30, Parts.GOLD, -1, 0)
			continue
		var games: Array = season.history.filter(func(one): return one.playoff_round > 0)
		var step := (r.size.y - 12) / 3
		for i in 3:
			var one: Dictionary = games[i]
			var line := Rect2(r.position.x + 10, r.position.y + 7 + i * step, r.size.x - 18, step - 5)
			p.poly(p.cut(line, 7), Color("14753a"))
			Kit.text(p, Kit.BOLD, ["QUARTERFINAL", "SEMIFINAL", "CHAMPIONSHIP"][i], line.position.x + 12, line.get_center().y, 20, Color.WHITE)
			p.squeeze(Kit.BOLD, one.rival, line.end.x - 148, line.get_center().y, 21, Color.WHITE, 120)
			p.loud("%d-%d" % one.score, line.end.x - 10, line.get_center().y, 26, Color.WHITE, 1, 4)
	var wide := (s.size.x - 8 - 7 * 8) / 8
	for i in 8:
		var who: Dictionary = moment.players[i]
		var r := Rect2(s.position.x + i * (wide + 8), bottom - row, wide, row)
		p.panel(r, Parts.FACE, true)
		p.draw_colored_polygon(p.strip(r, 3, row - 50), Parts.flat(Parts.side_color(i > 3)))
		p.bust(Parts.face_name(who.perk, i > 3), Rect2(r.position + Vector2(8, 4), Vector2(wide - 8, row - 54)))
		p.squeeze(Kit.BOLD, who.perk, r.get_center().x + 1, r.end.y - 34, 21, Color.WHITE, wide - 10)
		Kit.text(p, Kit.BOLD, who.position, r.get_center().x + 1, r.end.y - 14, 20, Parts.GOLD, 0)
	_ending_buttons(p)


## FIRED or ELIMINATED: what ended it, and how far you got.
static func lost(p: Parts, season: Dictionary) -> void:
	var s := p.safe
	var fired: bool = season.ending == "FIRED"
	var last: Dictionary = season.history[-1]
	p.turf()
	var band := Rect2(-20, s.position.y + 16, p.size.x + 40, 176 if p.phone else 200)
	p.draw_rect(Rect2(band.position + Vector2(0, 8), band.size), Parts.BLACK)
	p.draw_rect(band, Color("b0231f"))
	for edge in [band.position.y, band.end.y - 5]:
		p.draw_rect(Rect2(band.position.x, edge, band.size.x, 5), Color.WHITE)
	p.helmet(Rect2(s.position.x + 10, band.position.y + 14, 210, band.size.y - 28), Color(season.color))
	var middle := p.size.x / 2 + 60
	p.loud(season.ending, middle, band.position.y + band.size.y * 0.42, 110, Color.WHITE, 0, 24)
	p.loud("3 LOSSES. YOUR RUN ENDS IN WEEK %d." % last.week if fired else "OUT IN THE %s." % season.round_name, middle, band.end.y - 36, 30, Parts.GOLD, 0, 10)
	var y := band.end.y + 22
	var box := Rect2(s.position.x, y, s.size.x - 8, s.end.y - 78 - 18 - y)
	p.panel(box)
	p.loud("HOW FAR YOU GOT", box.position.x + 24, y + 24, 28, Parts.GOLD, -1, 0)
	p.loud("%d-%d" % season.record, box.end.x - 14, y + 24, 34, Color.WHITE, 1, 0)
	var count := 13
	var wide := (box.size.x - 26 - 12 * 6 - 14) / count
	var tall := box.size.y - 60
	for i in count:
		var played: Dictionary = season.history[i] if i < season.history.size() else {}
		var r := Rect2(box.position.x + 14 + i * (wide + 6) + (14 if i > 9 else 0), y + 48, wide, tall)
		if i == season.history.size() - 1:
			p.poly(p.cut(r.grow(5), 9), Parts.GOLD)
		p.poly(p.cut(r, 8), {"WIN": Color("14753a"), "LOSS": Color("b0231f"), "BYE": Parts.TEAL.darkened(0.2)}[played.result] if played else Color(Parts.WELL, 0.8))
		var ink := Color.WHITE if played else Color("8d97a0")
		var center := r.get_center().x
		Kit.text(p, Kit.BOLD, "WK %d" % (i + 1) if i < 10 else ["QUARTER", "SEMI", "FINAL"][i - 10], center, r.position.y + 18, 20, ink, 0, wide)
		if played.get("result", "BYE") == "BYE":
			if played:
				p.loud("BYE", center, r.get_center().y + 8, 26, ink, 0, 0)
			continue
		p.loud(played.result[0], center, r.get_center().y + 2, 42, ink, 0, 6)
		p.loud("%d-%d" % played.score, center, r.end.y - 20, p.fit("%d-%d" % played.score, 24, wide - 6), ink, 0, 4)
	_ending_buttons(p)


# -- pause -----------------------------------------------------------------------------------


## Over the screen it stops, which stays faint behind it.
static func pause(p: Parts, moment: Dictionary) -> void:
	p.draw_rect(Rect2(Vector2.ZERO, p.size), Color(0.03, 0.05, 0.05, 0.72))
	var s := p.safe
	var tall := 520.0
	var r := Rect2(p.size.x / 2 - 430, s.get_center().y - tall / 2, 860, tall)
	p.panel(r)
	p.loud("PAUSED", r.position.x + 30, r.position.y + 42, 54, Parts.GOLD, -1, 12)
	Kit.text(p, Kit.BOLD, moment.about, r.end.x - 20, r.position.y + 44, 22, Parts.QUIET, 1)
	var y := r.position.y + 92
	var half := 390.0
	var x := r.position.x + 22
	for one in [["KEEP PLAYING", true, Parts.BLUE, 130], ["RETURN TO MENU", false, Parts.BLUE, 108], ["QUIT RUN", false, Parts.BAD, 108]]:
		p.wide_button(Rect2(x, y, half, one[3]), one[0], "", one[1], false, "", 0, one[2])
		y += one[3] + 23
	var side := Rect2(x + half + 30, r.position.y + 92, r.end.x - x - half - 52, 392)
	p.poly(p.cut(side, 9), Parts.WELL)
	p.loud("SETTINGS", side.position.x + 18, side.position.y + 28, 30, Parts.GOLD, -1, 0)
	for i in 3:
		var row := Rect2(side.position.x + 14, side.position.y + 58 + i * 108, side.size.x - 28, 98)
		Kit.text(p, Kit.BOLD, ["MUSIC", "SOUND", "PLAYTEST LOG"][i], row.position.x + 6, row.position.y + 16, 23, Color.WHITE)
		if i == 2:
			for k in 2:
				p.wide_button(Rect2(row.position.x + 4 + k * 170, row.position.y + 34, 158, 56), ["ON", "OFF"][k], "", k == 0)
			continue
		p.wide_button(Rect2(row.position.x + 4, row.position.y + 34, 64, 56), "-")
		p.wide_button(Rect2(row.end.x - 70, row.position.y + 34, 64, 56), "+")
		for k in 10:
			p.draw_rect(Rect2(row.position.x + 84 + k * 18, row.position.y + 42, 13, 40), Parts.BARS if k < [6, 8][i] else Parts.BAR)


# -- collection ------------------------------------------------------------------------------


const TABS := ["PLAYS", "PLAYERS", "COACHES", "UPGRADES"]


static func collection(p: Parts, tab: int) -> void:
	_head(p, "COLLECTION", "EVERYTHING IN THE GAME", "BACK")
	var s := p.safe
	var x := s.position.x + 300
	var each := (s.end.x - 252 - 18 - x - 24) / 4
	for i in 4:
		p.wide_button(Rect2(x + i * (each + 8), s.position.y, each, _top(p)), TABS[i], "", i == tab)
	var y := s.position.y + _top(p) + 14
	var side := 330.0
	var area := Rect2(s.position.x, y, s.size.x - 8 - side - 14, s.end.y - 6 - y)
	var info := Rect2(area.end.x + 14, y, side, area.size.y)
	p.section(area)
	p.panel(info)
	[_plays, _people, _staff, _upgrades][tab].call(p, area, info)


static func _group(p: Parts, area: Rect2, words: String) -> void:
	p.loud(words, area.position.x + 18, area.position.y + 17, 24, Parts.GOLD)


## A grid of "count" cells under a heading: calls draw(rect, index).
static func _grid(area: Rect2, count: int, across: int, draw: Callable) -> void:
	var rows := ceili(count / float(across))
	var cell := Vector2((area.size.x - 20 - (across - 1) * 8) / across, (area.size.y - 38 - (rows - 1) * 7) / rows)
	for i in count:
		draw.call(Rect2(area.position + Vector2(10 + i % across * (cell.x + 8), 32 + i / across * (cell.y + 7)), cell), i)


static func _cell(p: Parts, r: Rect2, name: String, photo: float, color: Color, hot: bool) -> Rect2:
	p.poly(p.cut(r, 8), Parts.TILE_GRAY, Parts.GOLD if hot else Color(1, 1, 1, 0.6), 4 if hot else 2)
	var held := Rect2(r.position + Vector2(3, 3), Vector2(r.size.x - 6, photo))
	p.draw_rect(held, Parts.flat(color))
	var words := Parts.break_lines(Kit.BOLD, name, 20, (r.size.x - 8) / 0.8)
	for i in words.size():
		p.squeeze(Kit.BOLD, words[i], r.get_center().x, (held.end.y + r.end.y) / 2 + (i - (words.size() - 1) / 2.0) * 18, 20, Color.WHITE, r.size.x - 8)
	return held


static func _about(p: Parts, r: Rect2, name: String, kind: String, one: Dictionary, more: Array) -> void:
	var y := r.position.y + r.size.y * 0.44
	p.name_band(r, r.size.y * 0.44 - 24, 44, name, Parts.STEEL, 29)
	Kit.text(p, Kit.BOLD, kind, r.get_center().x + 2, y + 40, 21, Parts.QUIET, 0)
	_line(p, one, Rect2(r.position.x + 14, y + 56, r.size.x - 24, 66), 0)
	for i in more.size():
		var row := Rect2(r.position.x + 12, y + 132 + i * 42, r.size.x - 20, 37)
		p.poly(p.cut(row, 7), Parts.WELL)
		Kit.text(p, Kit.BOLD, more[i][0], row.position.x + 12, row.get_center().y, 21, Parts.QUIET)
		Kit.text(p, p.lean, more[i][1], row.end.x - 10, row.get_center().y, 23, more[i][2], 1)


static func _people(p: Parts, area: Rect2, info: Rect2) -> void:
	for side in 2:
		var names := Perks.names(Perks.PERK, side == 1)
		var half := Rect2(area.position + Vector2(0, side * area.size.y / 2), Vector2(area.size.x, area.size.y / 2 - 4))
		_group(p, half, ["OFFENSE", "DEFENSE"][side])
		_grid(half, names.size(), 6, func(r, i):
			var held := _cell(p, r, names[i], r.size.y - 27, Parts.side_color(side == 1), side == 0 and i == 1)
			p.bust(Parts.face_name(names[i], side == 1), held))
	var name: String = Perks.names(Perks.PERK, false)[1]
	p.draw_colored_polygon(p.strip(info, 2, info.size.y * 0.44), Parts.flat(Parts.RED))
	p.bust(Parts.face_name(name, false), Rect2(info.position + Vector2(8, 6), Vector2(info.size.x - 10, info.size.y * 0.44 - 6)))
	_about(p, info, name, "OFFENSE PLAYER", {when = Perks.when(Perks.PERK, name), line = Perks.line(Perks.PERK, name)}, [["DRAFTED", "40 TO 60 POWER", Color.WHITE], ["TRANSFER", "%d TO %d POWER" % [58, 68], Color.WHITE], ["TRANSFERS START", "WEEK 5", Parts.GOLD]])


static func _staff(p: Parts, area: Rect2, info: Rect2) -> void:
	var heads := Perks.names(Perks.HEAD, false) + Perks.names(Perks.HEAD, true)
	var top := Rect2(area.position, Vector2(area.size.x, area.size.y * 0.54))
	_group(p, top, "HEAD COACHES")
	_grid(top, heads.size(), 6, func(r, i):
		var held := _cell(p, r, heads[i], r.size.y - 27, Parts.side_color(Perks.for_defense(Perks.HEAD, heads[i])), i == 0)
		p.art(Parts.coach_art(heads[i]), held.grow(-2)))
	var others := Perks.names(Perks.ASSISTANT, false) + Perks.names(Perks.ASSISTANT, true)
	var low := Rect2(area.position + Vector2(0, area.size.y * 0.54 + 2), Vector2(area.size.x, area.size.y * 0.46 - 6))
	_group(p, low, "ASSISTANT COACHES")
	_grid(low, others.size(), 7, func(r, i):
		var held := _cell(p, r, others[i], r.size.y - 44, Parts.side_color(Parts.coach_defends(others[i])), false)
		p.art(Parts.assistant_art(others[i]), held.grow(-2)))
	p.coach_photo(p.strip(info, 2, info.size.y * 0.44), Rect2(info.position + Vector2(8, 6), Vector2(info.size.x - 10, info.size.y * 0.44 - 26)), heads[0], true)
	_about(p, info, heads[0], "HEAD COACH, OFFENSE", {when = Perks.when(Perks.HEAD, heads[0]), line = Perks.line(Perks.HEAD, heads[0])}, [["PICKED", "AT THE START", Color.WHITE]])


static func _plays(p: Parts, area: Rect2, info: Rect2) -> void:
	var top := Rect2(area.position, Vector2(area.size.x, area.size.y * 0.42))
	_group(p, top, "THE 4 PLAYS")
	_grid(top, 4, 4, func(r, i):
		var held := _cell(p, r, "", r.size.y - 52, Parts.RED, i == 1)
		_play_mark(p, i, held.get_center(), held.size.y * 0.88)
		var play: Dictionary = Rules.PLAYS[i]
		p.squeeze(Kit.BOLD, Rules.NAMES[i], r.get_center().x, r.end.y - 35, 21, Color.WHITE, r.size.x - 8)
		p.squeeze(Kit.BOLD, "%d TO %d YARDS" % [play.low, play.high], r.get_center().x, r.end.y - 13, 20, Parts.GOLD, r.size.x - 8))
	var names := Items.TABLE["NEW PLAY"].keys().filter(func(one): return one != "")
	var low := Rect2(area.position + Vector2(0, area.size.y * 0.42 + 4), Vector2(area.size.x, area.size.y * 0.58 - 8))
	_group(p, low, "SPECIAL CARDS")
	_grid(low, names.size(), 4, func(r, i):
		var color: Color = Parts.RARITY[Items.RARITIES[Items.rarity("NEW PLAY", names[i])]]
		p.poly(p.cut(r, 8), Parts.INK, color, 4)
		p.stack([[names[i], p.lean, 24, Color.WHITE], [Perks.line(Perks.CARD, names[i], 1), Kit.BOLD, 20, Parts.GOLD]], r.grow(-8), 0, 0.92))
	var play: Dictionary = Rules.PLAYS[1]
	p.draw_colored_polygon(p.strip(info, 2, info.size.y * 0.44), Parts.flat(Parts.RED))
	_play_mark(p, 1, info.position + Vector2(info.size.x / 2 + 4, info.size.y * 0.2), info.size.y * 0.32)
	_about(p, info, Rules.NAMES[1], "THE RB'S PLAY", {when = "", line = "%d TO %d YARDS. IT GAINS MOST AGAINST SHORT PASS D." % [play.low, play.high]},
		[["BIG PLAY", "%d%%" % play.big_play, Parts.BARS], ["TURNOVER", "%d%%" % play.turnover, Parts.TIRED], ["LOSS", "%d%%" % play.loss, Parts.TIRED], ["TIME", "%d SECONDS" % play.seconds, Color.WHITE]].slice(0, 3 if p.phone else 4))


static func _upgrades(p: Parts, area: Rect2, info: Rect2) -> void:
	var kinds := [["POWER", "POWER"], ["BIG PLAY", "BIG PLAY"], ["STAMINA", "STAMINA"], ["TURNOVER", "TURNOVER (DEFENSE)"]]
	var top := Rect2(area.position, Vector2(area.size.x, area.size.y * 0.66))
	_group(p, top, "PLAYER UPGRADES")
	var wide := (top.size.x - 20 - 150 - 32) / 4
	var tall := (top.size.y - 38 - 26 - 21) / 4
	for i in 4:
		Kit.text(p, Kit.BOLD, Items.RARITIES[i], top.position.x + 168 + i * (wide + 8) + wide / 2, top.position.y + 42, 21, Parts.RARITY[Items.RARITIES[i]], 0)
		var y := top.position.y + 56 + i * (tall + 7)
		p.stack([[kinds[i][1], Kit.BOLD, 21, Color.WHITE]], Rect2(top.position.x + 14, y, 142, tall), -1)
		for k in 4:
			var r := Rect2(top.position.x + 164 + k * (wide + 8), y, wide, tall)
			var name: String = Items.TABLE["UPGRADE"].keys().filter(func(one): return (one == kinds[i][0] or one.begins_with(kinds[i][0] + " ") and one.right(1).is_valid_int()) and Items.rarity("UPGRADE", one) == k).reduce(func(_a, one): return one, "")
			if not name:
				p.poly(p.cut(r, 8), Color(Parts.WELL, 0.6))
				continue
			var hot := i == 0 and k == 2
			p.poly(p.cut(r, 8), Parts.TILE_GRAY, Parts.GOLD if hot else Parts.RARITY[Items.RARITIES[k]], 5 if hot else 3)
			var line := Parts.number_first(Perks.line(Perks.DEFENDER if i == 3 else Perks.PLAYER, name))
			p.stack(([[line[0], p.lean, 28, Parts.GOLD]] if line[0] else []) + [[line[1], Kit.BOLD, 20, Color.WHITE]], r.grow(-4), 0, 0.9, 0.86)
	var low := Rect2(area.position + Vector2(0, area.size.y * 0.66 + 2), Vector2(area.size.x, area.size.y * 0.34 - 6))
	_group(p, low, "THE REST OF THE SHOP")
	var rest := ["SCHEME", "CARD UPGRADE", "REMOVE ONE CARD", "TRANSFER", "BYE WEEK", "CHALLENGE"]
	_grid(low, 6, 6, func(r, i):
		var offer := {kind = rest[i], name = "", side = "defense" if rest[i] == "SCHEME" else "offense", family = 0}
		var held := _cell(p, r, Parts.KINDS[rest[i]][0], r.size.y - 46, Parts.kind_color(offer), false)
		p.offer_art(offer, PackedVector2Array([held.position, Vector2(held.end.x, held.position.y), held.end, Vector2(held.position.x, held.end.y)]), held.grow(-3), Parts.face_name("HOME RUN", false)))
	p.draw_colored_polygon(p.strip(info, 2, info.size.y * 0.44), Parts.flat(Parts.RED))
	p.loud(Parts.number_first(Perks.line(Perks.PLAYER, "POWER 3"))[0], info.get_center().x + 2, info.position.y + info.size.y * 0.2, 110, Parts.GOLD, 0, 20)
	_about(p, info, "POWER", "PLAYER UPGRADE", {when = "", line = Perks.line(Perks.PLAYER, "POWER 3") + " FOR ONE PLAYER"}, [["RARITY", "RARE", Parts.RARITY.RARE], ["FROM", "WEEK %d" % Items.UNLOCKS[2], Color.WHITE], ["PRICE", "%d AP" % Items.price("UPGRADE"), Parts.GOLD]])
