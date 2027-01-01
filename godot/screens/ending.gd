extends "res://screens/page.gd"
## How a run ends. CHAMPIONS: the trophy, your playoff games, and your eight, with paper that falls for a few seconds, or until a press. FIRED or
## ELIMINATED: what ended it, and every week you played.

const Season = preload("res://rules/season.gd")
const FALL := 4.0  # seconds until all the paper has come down
const FAINT := Color("8d97a0")

var season := {}  # the run's season_view
var players := []
var fallen := 0.0  # seconds since it was thrown
var bits := []  # [where it ends, its turn there, its color, when it starts, how long it falls]
var paper := Parts.new(_paint_paper)


func _init() -> void:
	super()
	add_child(paper)
	move_child(top, -1)


func fit_to(whole: Vector2, area: Rect2, on_phone: bool) -> void:
	paper.fit_to(whole, area, on_phone)
	super(whole, area, on_phone)


func look() -> void:
	season = host.run.season_view()
	players = host.run.team_view().players
	var dice := RandomNumberGenerator.new()
	dice.seed = 8
	bits = [] if season.ending != "CHAMPION" else range(130).map(func(i): return [Vector2(dice.randf() * size.x, dice.randf() * size.y), dice.randf() * TAU,
		[Parts.GOLD, Color(season.color).lightened(0.2), Color.WHITE][i % 3], fposmod(i * 0.618, 1.0) * FALL * 0.45, FALL * (0.4 + 0.15 * fposmod(i * 0.37, 1.0))])


# -- pressing --------------------------------------------------------------------------------


func _new() -> Rect2:
	return Rect2(p.safe.end.x - 8 - 400, p.safe.end.y - 78, 400, 72)


func _menu() -> Rect2:
	return Rect2(p.safe.position.x, p.safe.end.y - 78, 300, 72)


func spots() -> Array:
	return [{id = ["new"], rect = _new()}, {id = ["menu"], rect = _menu()}]


func press(id: Array) -> void:
	if id == ["new"]:
		host.new_run(season.difficulty)
	elif id == ["menu"]:
		host.to_menu()


func escape() -> void:
	host.to_menu()


func hear(event: InputEvent) -> void:
	if falling() and (event is InputEventScreenTouch or event is InputEventMouseButton) and event.pressed:
		finish()  # and nothing else
		return
	super(event)


# -- the paper -------------------------------------------------------------------------------


func falling() -> bool:
	return bits and fallen < FALL


func tick(delta: float) -> void:
	if falling():
		fallen += delta
		paper.queue_redraw()


func finish() -> void:
	fallen = FALL
	paper.queue_redraw()


func pointed() -> void:
	top.queue_redraw()


func _paint_paper(p: Parts) -> void:
	for one in bits:
		var left := 1 - clampf((fallen - one[3]) / one[4], 0, 1)
		var at: Vector2 = one[0] + Vector2(sin(left * 9 + one[1]) * 40 * left, -(size.y + 40) * left)
		if at.y > -12:
			p.draw_set_transform(at, one[1] + left * 14)
			p.draw_rect(Rect2(-7, -4, 14, 8), one[2])
	p.draw_set_transform(Vector2.ZERO)


# -- drawing ---------------------------------------------------------------------------------


func paint(p: Parts) -> void:
	p.turf()
	if season.ending == "CHAMPION":
		for i in 14:  # light from behind the trophy
			var a := TAU * i / 14 + 0.1
			var from := Vector2(size.x / 2, size.y * 0.42)
			p.draw_colored_polygon(PackedVector2Array([from, from + Vector2.from_angle(a) * 1200, from + Vector2.from_angle(a + TAU / 28) * 1200]), Color(1, 0.84, 0.04, 0.09))


func paint_top(p: Parts) -> void:
	if season.ending == "CHAMPION":
		_champions(p)
	else:
		_lost(p)
	p.wide_button(_new(), "NEW RUN", "", true, false, "", state(["new"]))
	p.wide_button(_menu(), "MENU", "", false, false, "", state(["menu"]))


func _champions(p: Parts) -> void:
	var s := p.safe
	var middle := size.x / 2
	p.loud("CHAMPIONS!", middle, s.position.y + (42 if p.phone else 50), 88 if p.phone else 104, Parts.GOLD, 0, 24)
	var row := 150.0 if p.phone else 176.0
	var bottom := _new().position.y - 16
	var y := s.position.y + (96 if p.phone else 116)
	var tall := bottom - row - 14 - y
	p.trophy(Vector2(middle, y + tall / 2), tall)
	var games: Array = season.history.filter(func(one): return one.playoff_round > 0)
	var r := Rect2(s.position.x, y + 8, middle - 150 - s.position.x, tall - 14)
	p.panel(r)
	p.helmet(Rect2(r.position + Vector2(16, 10), Vector2(170, r.size.y - 20)), Color(season.color))
	var x := r.position.x + 196
	p.loud(season.name, x, r.position.y + r.size.y * 0.3, p.fit(season.name, 44, r.end.x - x - 10), Color.WHITE)
	Kit.text(p, Kit.BOLD, "SEASON", x, r.position.y + r.size.y * 0.6, 22, Parts.QUIET)
	p.loud("%d-%d" % season.record, x + 80, r.position.y + r.size.y * 0.6, 30, Color.WHITE, -1, 0)
	Kit.text(p, Kit.BOLD, "PLAYOFFS", x, r.position.y + r.size.y * 0.82, 22, Parts.QUIET)
	p.loud("%d-0" % games.size(), x + 96, r.position.y + r.size.y * 0.82, 30, Parts.GOLD, -1, 0)
	r = Rect2(middle + 150, y + 8, s.end.x - 8 - middle - 150, tall - 14)
	p.panel(r)
	var step := (r.size.y - 12) / games.size()
	for i in games.size():
		var line := Rect2(r.position.x + 10, r.position.y + 7 + i * step, r.size.x - 18, step - 5)
		p.poly(p.cut(line, 7), Parts.WON)
		Kit.text(p, Kit.BOLD, Season.ROUNDS[i], line.position.x + 12, line.get_center().y, 20, Color.WHITE)
		p.squeeze(Kit.BOLD, games[i].rival, line.end.x - 148, line.get_center().y, 21, Color.WHITE, 120)
		p.loud("%d-%d" % games[i].score, line.end.x - 10, line.get_center().y, 26, Color.WHITE, 1, 4)
	var wide := (s.size.x - 8 - 7 * 8) / 8
	for i in 8:
		var who: Dictionary = players[i]
		var defense: bool = who.side == "defense"
		r = Rect2(s.position.x + i * (wide + 8), bottom - row, wide, row)
		p.panel(r, Parts.FACE, true)
		p.draw_colored_polygon(p.strip(r, 3, row - 50), Parts.flat(Parts.side_color(defense)))
		p.bust(Parts.face_name(who.perk, defense), Rect2(r.position + Vector2(8, 4), Vector2(wide - 8, row - 54)))
		p.squeeze(Kit.BOLD, who.perk, r.get_center().x + 1, r.end.y - 34, 21, Color.WHITE, wide - 10)
		Kit.text(p, Kit.BOLD, who.position, r.get_center().x + 1, r.end.y - 14, 20, Parts.GOLD, 0)


## FIRED or ELIMINATED, and how far you got.
func _lost(p: Parts) -> void:
	var s := p.safe
	var history: Array = season.history
	var band := Rect2(-20, s.position.y + 16, size.x + 40, 176 if p.phone else 200)
	p.draw_rect(Rect2(band.position + Vector2(0, 8), band.size), Parts.BLACK)
	p.draw_rect(band, Parts.LOST)
	for edge in [band.position.y, band.end.y - 5]:
		p.draw_rect(Rect2(band.position.x, edge, band.size.x, 5), Color.WHITE)
	p.helmet(Rect2(s.position.x + 10, band.position.y + 14, 210, band.size.y - 28), Color(season.color))
	var middle := size.x / 2 + 60
	p.loud(season.ending, middle, band.position.y + band.size.y * 0.42, 110, Color.WHITE, 0, 24)
	p.loud("%d LOSSES. YOUR RUN ENDS IN WEEK %d." % [season.record[1], history[-1].week] if season.ending == "FIRED" else "OUT IN THE %s." % season.round_name, middle, band.end.y - 36, 30, Parts.GOLD, 0, 10)
	var y := band.end.y + 22
	var box := Rect2(s.position.x, y, s.size.x - 8, _new().position.y - 18 - y)
	p.panel(box)
	p.loud("HOW FAR YOU GOT", box.position.x + 24, y + 24, 28, Parts.GOLD, -1, 0)
	p.loud("%d-%d" % season.record, box.end.x - 14, y + 24, 34, Color.WHITE, 1, 0)
	var count: int = season.weeks + Season.ROUNDS.size()
	var wide := (box.size.x - 26 - (count - 1) * 6 - 14) / count
	for i in count:
		var final: bool = i >= season.weeks
		var r := Rect2(box.position.x + 14 + i * (wide + 6) + (14 if final else 0), y + 48, wide, box.size.y - 60)
		if i == history.size() - 1:
			p.poly(p.cut(r.grow(5), 9), Parts.GOLD)
		_week(p, r, ["QUARTER", "SEMI", "FINAL"][i - season.weeks] if final else "WK %d" % (i + 1), history[i] if i < history.size() else {})


static func _week(p: Parts, r: Rect2, words: String, played: Dictionary) -> void:
	p.poly(p.cut(r, 8), {"WIN": Parts.WON, "LOSS": Parts.LOST, "BYE": Parts.TEAL.darkened(0.2)}[played.result] if played else Color(Parts.WELL, 0.8))
	var center := r.get_center()
	Kit.text(p, Kit.BOLD, words, center.x, r.position.y + 18, 20, Color.WHITE if played else FAINT, 0, r.size.x)
	if not played:
		return
	if played.result == "BYE":
		p.loud("BYE", center.x, center.y + 8, 26, Color.WHITE, 0, 0)
		return
	p.loud(played.result[0], center.x, center.y + 2, 42, Color.WHITE, 0, 6)
	p.loud("%d-%d" % played.score, center.x, r.end.y - 20, p.fit("%d-%d" % played.score, 24, r.size.x - 6), Color.WHITE, 0, 4)
