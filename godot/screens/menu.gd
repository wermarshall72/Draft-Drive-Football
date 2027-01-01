extends "res://screens/page.gd"
## The MAIN MENU, over a stadium at night. What stands still is drawn once (paint); the crowd, stars, and lamps take a step 8 times a second, and the
## flags wave 32 times.

const LOOP := 4.0  # seconds before the movement starts over
const STEPS := 8.0
const WAVES := 32.0
const LEVELS := ["EASY", "STANDARD", "HARD"]
const WIDE := 560.0  # every button's

var color := Color.WHITE
var going := ""  # the saved run, in words
var time := 0.0
var stars := []  # [rect, how often it blinks, when]
var heads := []  # the crowd: [where, when, color]
var night := Parts.new(_paint_night)
var flags := Parts.new(_paint_flags)


func _init() -> void:
	super()
	add_child(night)
	add_child(flags)
	move_child(top, -1)


func fit_to(whole: Vector2, area: Rect2, on_phone: bool) -> void:
	for layer in [night, flags]:
		layer.fit_to(whole, area, on_phone)
	super(whole, area, on_phone)


func look() -> void:
	color = Color(host.profile.color)
	going = host.about_run() if host.saved.run else ""
	var dice := RandomNumberGenerator.new()
	dice.seed = 4
	stars = range(60).map(func(_i): return [Rect2(Vector2(dice.randf() * size.x, dice.randf() * (_ground() - 230)).snapped(Vector2(4, 4)), Vector2(4, 4)), dice.randi_range(1, 3), dice.randf()])
	heads = []
	for tier in 2:
		for row in 7:
			for col in int(size.x / 12) + 1:
				var pick := dice.randf()
				var phase := dice.randf()
				if pick <= 0.8:  # some in your color, some in gold
					heads.append([Vector2(col * 12 + (row % 2) * 6, _stand() + 12 + tier * 82 + row * 10), phase * 0.35 + col * 0.02,
						color.lightened(0.15) if pick < 0.34 else Parts.GOLD.darkened(0.12) if pick < 0.5 else Color("c9d1d9") if pick < 0.6 else Color("55616d")])
	for layer in [night, flags]:
		layer.queue_redraw()


func tick(delta: float) -> void:
	var was := time
	time += delta
	if int(was * STEPS) != int(time * STEPS):
		night.queue_redraw()
	if int(was * WAVES) != int(time * WAVES):
		flags.queue_redraw()


func pointed() -> void:
	top.queue_redraw()


# -- pressing --------------------------------------------------------------------------------


## {continue, new (the box round the three levels), EASY, STANDARD, HARD, collection, settings, quit, plate, team}
func _places() -> Dictionary:
	var made := {}
	var s := p.safe
	var tall := 72.0 if p.phone else 70.0
	var left := s.position.x + 8
	var y := s.position.y + (82 if p.phone else 196)
	if going:
		made["continue"] = Rect2(left, y, WIDE, tall)
		y += tall + 58
	made.new = Rect2(left, y, WIDE + 6, tall + 48)
	var each := (WIDE - 14 - 20) / 3
	for i in 3:
		made[LEVELS[i]] = Rect2(left + 10 + i * (each + 10), y + 38, each, tall)
	y += tall + 62
	for one in ["collection", "settings", "quit"]:
		made[one] = Rect2(left, y, WIDE, tall)
		y += tall + (10 if p.phone else 14)
	made.plate = Rect2(s.end.x - 330, s.position.y + 4, 318, 74)
	made.team = Rect2(made.plate.end.x - 104, made.plate.position.y + 10, 94, 54)
	return made


func spots() -> Array:
	var at := _places()
	return at.keys().filter(func(one): return one not in ["new", "plate"]).map(func(one): return {id = [one], rect = at[one]})


func press(id: Array) -> void:
	match id[0] if id else "":
		"continue": host.resume()
		"team", "settings", "collection": host.open(id[0])
		"quit": host.leave()
		"EASY", "STANDARD", "HARD":
			if going:
				host.open("ask", {title = "START A NEW RUN?", text = "YOUR SAVED RUN WILL BE GONE: %s." % going, yes = "START A NEW RUN", no = "KEEP MY RUN", then = host.new_run.bind(id[0])})
			else:
				host.new_run(id[0])


func escape() -> void:
	pass


# -- drawing ---------------------------------------------------------------------------------


func _ground() -> float:
	return size.y * 0.62


func _stand() -> float:
	return _ground() - 168


func _towers() -> Array:  # kept clear of the logo
	return [0.53, 0.98] if p.phone else [0.56, 0.9]


func paint(p: Parts) -> void:
	var w := size.x
	var ground := _ground()
	p.draw_rect(Rect2(Vector2.ZERO, size), Color("0c1118"))
	p.draw_rect(Rect2(0, ground - 330, w, 330), Color("121a24"))
	for at in _towers():
		var lamp := Vector2(w * at, ground - 290)
		p.draw_rect(Rect2(lamp.x - 5, lamp.y, 10, 160), Color("2a343f"))
		for ring in [[150.0, 0.05], [110.0, 0.07], [75.0, 0.1]]:
			p.draw_circle(lamp, ring[0], Color(1, 0.97, 0.8, ring[1]))
	p.draw_rect(Rect2(0, _stand(), w, 168), Color("1b232c"))
	for tier in 2:
		p.draw_rect(Rect2(0, _stand() + 83 + tier * 82, w, 7), Color("0c1118"))
	p.draw_rect(Rect2(0, ground - 14, w, 14), color)
	p.draw_rect(Rect2(0, ground - 4, w, 4), Color.WHITE)
	var deep := size.y - ground
	for i in 9:  # the field, going away
		p.draw_rect(Rect2(0, ground + deep * i * i / 81.0, w, deep * (2 * i + 1) / 81.0 + 1), Color("1d7434") if i % 2 else Color("19662d"))
	for i in range(-8, 9):
		p.draw_line(Vector2(w / 2 + i * w * 0.07, ground), Vector2(w / 2 + i * w * 0.2, size.y), Color(1, 1, 1, 0.4), 3)


## The stars blink, a lamp at a time dims, and the crowd bobs.
func _paint_night(p: Parts) -> void:
	var t := int(time * STEPS) / STEPS / LOOP
	for one in stars:
		p.draw_rect(one[0], Color(1, 1, 1, 0.35 + 0.3 * sin(TAU * (t * one[1] + one[2]))))
	for i in 2:
		var at := Vector2(size.x * _towers()[i], _ground() - 290)
		p.draw_rect(Rect2(at.x - 52, at.y - 26, 104, 52), Color("2a343f"))
		for lamp in 15:
			var on := 1.0 if (lamp + i * 7) % 15 != int(t * 15) % 15 else 0.75
			p.draw_rect(Rect2(at.x - 46 + lamp % 5 * 19, at.y - 21 + lamp / 5 * 15, 15, 11), Color(1, 0.96, 0.78) * Color(on, on, on))
	for one in heads:
		p.draw_rect(Rect2(one[0] - Vector2(0, roundf(maxf(0, sin(TAU * (t * 4 + one[1])))) * 4), Vector2(6, 7)), one[2])


func _paint_flags(p: Parts) -> void:
	for i in int(size.x / 118) + 1:
		var at := Vector2(40 + i * 118, _stand())
		p.draw_rect(Rect2(at.x, at.y - 46, 4, 48), Color("c9d1d9"))
		var high := PackedVector2Array()
		var low := PackedVector2Array()
		for step in 6:
			var wave := sin(TAU * (time / LOOP * 3 - step * 0.16 + i * 0.3)) * step * 1.1
			high.append(at + Vector2(4 + step * 8, -46 + wave))
			low.insert(0, at + Vector2(4 + step * 8, -20 + wave))
		p.draw_colored_polygon(high + low, color if i % 2 == 0 else Parts.GOLD)


func paint_top(p: Parts) -> void:
	var s := p.safe
	var lines := ["DRAFT DRIVE FOOTBALL"] if p.phone else ["DRAFT DRIVE", "FOOTBALL"]  # one line leaves an iPhone room for every button
	var tall := 54 if p.phone else 78
	var logo := s.position + Vector2(14, 38 if p.phone else 56)
	for i in lines.size():
		p.loud(lines[i], logo.x, logo.y + i * tall * 0.95, tall, Parts.GOLD, -1, int(tall * 0.24))
	Kit.football(p, logo + Vector2(Kit.width(p.lean, lines[-1], tall) + tall * 0.7, (lines.size() - 1) * tall * 0.95), tall * 1.05, -0.2)
	p.big_helmet(Vector2(s.end.x - (205 if p.phone else 260), s.end.y - 185), 330, color)
	var at := _places()
	if going:
		var r: Rect2 = at["continue"]
		p.panel(r.grow_individual(0, 0, 0, 42), Parts.WELL)
		p.wide_button(r, "CONTINUE", "", true, false, "", state(["continue"]))
		Kit.text(p, Kit.BOLD, going, r.get_center().x, r.end.y + 22, 22, Color.WHITE, 0, WIDE - 20)
	p.section(at.new)
	p.loud("NEW RUN", at.new.position.x + 18, at.new.position.y + 19, 26, Parts.GOLD)
	for one in LEVELS + ["collection", "settings", "quit"]:
		p.wide_button(at[one], one.to_upper(), "", false, false, "", state([one]))
	p.panel(at.plate)
	Kit.text(p, Kit.BOLD, "YOUR TEAM", at.plate.position.x + 18, at.plate.position.y + 20, 21, Parts.QUIET)
	p.loud(host.profile.name, at.plate.position.x + 18, at.plate.position.y + 50, p.fit(host.profile.name, 34, 190), Color.WHITE)
	p.wide_button(at.team, "EDIT", "", false, false, "", state(["team"]))
	var y: float = at.plate.end.y + 18
	for words in host.notes:  # what went wrong with the files
		var room := 540.0
		var high := 24.0 + 24 * Parts.break_lines(Kit.BOLD, words, 22, room - 40).size()
		var r := Rect2(s.end.x - 12 - room, y, room, high)
		p.panel(r, Parts.FLAG)
		p.stack([[words, Kit.BOLD, 22, Color.WHITE]], r.grow_individual(-20, -8, -20, -8), -1, 1.0, 1.05)
		y += high + 14
