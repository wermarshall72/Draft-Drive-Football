extends "res://looks/look_impact.gd"
## The chosen look, on every kind of screen a match has. "now" holds the moment on show: a hand, schemes, or a result.

const Moments = preload("res://looks/moments.gd")
const VIEWS := ["offense", "fourth-down", "late-kick", "defense", "defense-window", "rival-drive", "take-ball", "touchdown"]
const SHOTS := [["offense", -1], ["offense", 1], ["fourth-down", -1], ["late-kick", -1],
	["defense", -1], ["defense", 0], ["defense-window", -1], ["rival-drive", -1], ["take-ball", -1], ["touchdown", -1]]
const GOOD := Color("1b9a49")
const BAD := Color("d0231f")
const GRAY := Color("525c6b")
const QUIET := Color("dde3ea")

var view := 0


func setup(moment: Dictionary, area: Rect2, on_phone: bool) -> void:
	super(moment, area, on_phone)
	show_view(VIEWS[0])


func show_view(name: String) -> void:
	view = VIEWS.find(name)
	now = [Moments.offense, Moments.fourth_down, Moments.late_kick, Moments.defense, Moments.defense_window, Moments.rival_drive, Moments.take_ball, Moments.touchdown][view].call()
	picked = -1
	queue_redraw()


func next_view(by: int) -> void:
	show_view(VIEWS[posmod(view + by, VIEWS.size())])


func _color(family: int) -> Color:
	return RUNS[2] if Rules.is_run(family) else PASSES[2]


func _draw() -> void:
	_turf()
	_score({})
	var on := picked
	if not now.has("hand"):
		picked = -1  # only a play has a window to show on the field
	_grass({})
	picked = on
	if now.has("result"):
		_result(now.result)
		return
	if now.has("drive"):
		_drive(now.drive)
		return
	if now.has("schemes"):
		_question()
	else:
		_button()
		if now.has("kicks"):
			_kicks()
	for i in 4:
		if i != picked:
			_one(i)
	if picked >= 0:
		_one(picked)
		if now.has("hand"):
			_matrix(now.hand[picked], {})


func _one(index: int) -> void:
	if now.has("hand"):
		_card(index, {})
	else:
		_scheme(index)


# -- offense ---------------------------------------------------------------------------------


func _kicks() -> void:
	var left := card_rect(3).end.x + (9 if phone else 8)
	var wide := 88.0 if phone else 100.0
	var punt := Rect2(left, safe.end.y - 58, wide, 50)
	var kick := Rect2(left, punt.position.y - 100, wide, 88)
	if now.has("no_punt"):
		kick.position.y = safe.end.y - 96
	else:
		_panel(punt, PASSES[2], 1)
		Kit.text(self, Kit.BOLD, "PUNT", punt.get_center().x + 3, punt.get_center().y, 22, Color.WHITE, 0, wide)
	_panel(kick, PASSES[2], 1)
	for i in 2:
		Kit.text(self, Kit.BOLD, ["FIELD", "GOAL"][i], kick.get_center().x + 3, kick.position.y + 16 + i * 21, 22, Color.WHITE, 0, wide)
	Kit.text(self, lean, "%d%%" % now.field_goal, kick.get_center().x + 3, kick.position.y + 66, 26, HEAT[2], 0, wide)


## A perk's trigger as a tag, gold when it counts right now, then what it does.
func _perk(who: Array, on: bool, middle: float, y: float, room: float) -> void:
	var tag := Kit.width(Kit.BOLD, who[3], 20) + 14
	var wide := tag + 8 + Kit.width(Kit.BOLD, who[4], 20)
	var left := middle - wide / 2
	draw_rect(Rect2(left, y - 10, tag, 20), HEAT[2] if on else GRAY)
	Kit.text(self, Kit.BOLD, who[3], left + 7, y, 20, BLACK if on else Color.WHITE)
	Kit.text(self, Kit.BOLD, who[4], left + tag + 8, y, 20, Color.WHITE)
	if wide > room:
		Kit.problems["perk line too wide: " + who[4]] = true


func _matrix(card: Dictionary, _c: Dictionary) -> void:
	var over := card_rect(picked)
	var wide := 352.0
	var tall := 200.0
	var area := Rect2(clampf(over.get_center().x - wide / 2, safe.position.x + 4, safe.end.x - wide - 4),
		maxf(over.position.y - 24 - tall, safe.position.y + (56 if phone else 64)), wide, tall)
	var from := _yard_x(now.spot) - 36
	var to := _yard_x(now.spot + card.high + 0.5) + 12
	if area.position.x < to and area.end.x > from:
		var left := from - wide - 6
		var go_left := left >= safe.position.x and (area.position.x - left < to - area.position.x or to + wide > safe.end.x - 4)
		area.position.x = left if go_left else to
	_panel(area, FACES[2], 1, true)
	var middle := area.get_center().x + 3
	var who: Array = Moments.OFFENSE[card.family]
	var name: String = who[1] + " " + who[2]
	_loud(lean, name, middle, area.position.y + 18, _fit(name, 25, wide - 24), Color.WHITE, 0, 0)
	_perk(who, card.perk_on, middle, area.position.y + 42, wide - 12)
	var play: Dictionary = Rules.PLAYS[card.family]
	var lines := ["BIG PLAY: %d TO %d MORE YARDS" % play.big_yards,
		"%s %d%%: LOSE %d TO %d YARDS" % ["LOSS" if Rules.is_run(card.family) else "SACK", card.loss, play.loss_yards[0], play.loss_yards[1]], "USES %d SECONDS" % card.seconds]
	for i in 3:
		Kit.text(self, Kit.BOLD, lines[i], middle, area.position.y + 62 + i * 18.5, 20, QUIET, 0, wide - 16)
	var cell := Vector2((wide - 24) / 2, 41)
	for scheme in 4:
		var rating := Rules.play_rating(card.family, scheme)
		var spot := Rect2(area.position + Vector2(10 + (scheme % 2) * (cell.x + 4), 111 + (scheme / 2) * (cell.y + 3)), cell)
		_poly(_cut(spot, 9), {GOOD = GOOD, BAD = BAD, OK = GRAY}[rating])
		Kit.shield(self, scheme, spot.position + Vector2(22, 20), 33, _color(scheme), Color.WHITE)
		Kit.text(self, lean, rating, spot.position.x + 43, spot.position.y + 11, 20, Color.WHITE)
		Kit.text(self, Kit.MEDIUM, Rules.NAMES[scheme] + " D", spot.position.x + 43, spot.position.y + 30, 20, Color.WHITE, -1, cell.x - 44)


# -- defense ---------------------------------------------------------------------------------


func _question() -> void:
	var field := _field()
	var area := Rect2(field.position.x + 138, field.get_center().y - 64, 590, 128)
	_panel(area, FACES[2], 1)
	var middle := area.get_center().x + 3
	_loud(lean, "WHAT WILL YOU STOP?", middle, area.position.y + 38, _fit("WHAT WILL YOU STOP?", 46, area.size.x - 40), HEAT[2], 0, 0)
	var words := "THE %s ARE" % now.rival
	var wide := Kit.width(Kit.BOLD, words, 22) + 12
	var chips := []
	for label in now.labels:
		chips.append(Kit.width(lean, label[0], 21) + 26)
		wide += chips[-1] + 12
	var x := middle - wide / 2 + 4
	Kit.text(self, Kit.BOLD, words, x, area.end.y - 32, 22, Color.WHITE)
	x += Kit.width(Kit.BOLD, words, 22) + 12
	for i in chips.size():
		_poly(_slant(Rect2(x, area.end.y - 48, chips[i], 32), 6), RUNS[2] if now.labels[i][1] else PASSES[2])
		Kit.text(self, lean, now.labels[i][0], x + chips[i] / 2 + 3, area.end.y - 32, 21, Color.WHITE, 0)
		x += chips[i] + 12


func _burst(photo: Rect2, color: Color) -> void:
	var back := PackedVector2Array([photo.position + Vector2(8, 2), Vector2(photo.end.x + 7, photo.position.y + 2), Vector2(photo.end.x + 3, photo.end.y), Vector2(photo.position.x + 4, photo.end.y)])
	draw_colored_polygon(back, color.darkened(0.3))
	var from := photo.get_center()
	for i in 18:
		var a := TAU * i / 18
		for piece in Geometry2D.intersect_polygons(PackedVector2Array([from, from + Vector2.from_angle(a) * 420, from + Vector2.from_angle(a + 0.17) * 420]), back):
			draw_colored_polygon(piece, color)


func _scheme(index: int) -> void:
	var scheme: Dictionary = now.schemes[index]
	var family: int = scheme.family
	var who: Array = Moments.DEFENSE[family]
	var color := _color(family)
	var hot := index == picked
	draw_set_transform(Vector2(0, -12) * lift[index])
	var area := card_rect(index)
	_panel(area, FACES[2], 1, hot)
	var x := area.position.x
	var middle := area.get_center().x
	var photo := Rect2(area.position + Vector2(3, 3), Vector2(area.size.x - 6, 136))
	if hot:  # its matrix takes the picture's place
		var cell := Vector2(110, 47)
		for play in 4:
			var rating: String = {GOOD = "BAD", BAD = "GOOD", OK = "OK"}[Rules.play_rating(play, family)]
			var spot := Rect2(photo.position + Vector2(8 + (play % 2) * (cell.x + 3), 4 + (play / 2) * (cell.y + 3)), cell)
			_poly(_cut(spot, 8), {GOOD = GOOD, BAD = BAD, OK = GRAY}[rating])
			Kit.symbol(self, play, spot.position + Vector2(19, 15), 23, Color.WHITE, BLACK)
			Kit.text(self, lean, rating, spot.position.x + 38, spot.position.y + 15, 21, Color.WHITE)
			Kit.text(self, Kit.MEDIUM, Rules.NAMES[play], spot.get_center().x, spot.position.y + 37, 20, Color.WHITE, 0, cell.x)
	else:
		_burst(photo, color)
		_head(who[0], middle - 6, photo.end.y - 42, 84, photo.end.y - 4, area.grow(5))
		Kit.shield(self, family, Vector2(x + 32, photo.position.y + 33), 48, color, Color.WHITE)
		var chip := Rect2(area.end.x - 66, photo.position.y + 4, 64, 48)
		_poly(_slant(chip, 5), BLACK)
		Kit.text(self, Kit.BOLD, who[2], chip.get_center().x + 3, chip.position.y + 13, 20, Color.WHITE, 0)
		Kit.text(self, lean, str(scheme.power), chip.get_center().x + 1, chip.position.y + 34, 24, Color.WHITE, 0)
	var band := Rect2(x - 7, photo.end.y - 34, area.size.x + 10, 38)
	_poly(_slant(band, 10), BLACK)
	_poly(_slant(band.grow_individual(-4, -4, -4, -4), 9), color)
	var name: String = Rules.NAMES[family] + " D"
	_loud(lean, name, middle + 2, photo.end.y - 15, _fit(name, 27, 214), Color.WHITE, 0, 9)
	var y := photo.end.y + 4
	if now.has("windows"):
		_holds(scheme, area, y)
	else:
		_stops(scheme, area, y)
	var foot := Rect2(x + 3, area.end.y - 82, area.size.x - 6, 79)
	draw_rect(Rect2(foot.position.x + 8, foot.position.y, foot.size.x - 12, 2), GRAY)
	Kit.text(self, lean, who[1], middle, foot.position.y + 17, _fit(who[1], 22, 214), Color.WHITE, 0)
	var tag := Kit.width(Kit.BOLD, who[3], 20) + 14
	draw_rect(Rect2(middle - tag / 2, foot.position.y + 30, tag, 21), HEAT[2] if scheme.perk_on else GRAY)
	Kit.text(self, Kit.BOLD, who[3], middle, foot.position.y + 40.5, 20, BLACK if scheme.perk_on else Color.WHITE, 0)
	Kit.text(self, Kit.BOLD, who[4], middle, foot.position.y + 64, 20, Color.WHITE, 0, foot.size.x - 4)
	draw_set_transform(Vector2.ZERO)


## Choice A: what it stops, what beats it, and how strong it is today (one bar is one yard).
func _stops(scheme: Dictionary, area: Rect2, y: float) -> void:
	var x := area.position.x
	for good in 2:
		var play: int = scheme.family if good == 0 else Rules.OPPOSITES[scheme.family]
		var row := Rect2(x + 8, y + 5 + good * 34, area.size.x - 16, 30)
		_poly(_cut(row, 7), GOOD if good == 0 else BAD)
		Kit.text(self, Kit.BOLD, ["STOPS", "BEATEN BY"][good], row.position.x + 9, row.get_center().y, 20, Color.WHITE)
		Kit.text(self, Kit.HEAVY, Rules.NAMES[play], row.end.x - 7, row.get_center().y, 20, Color.WHITE, 1, 110)
	var tired: bool = scheme.bars < Rules.FULL_BARS
	Kit.text(self, Kit.BOLD, "TIRED" if tired else "STRENGTH", x + 13, y + 88, 20, Color("ff6a5e") if tired else QUIET)
	for pip in 5 + scheme.extra:
		var spot := Rect2(area.end.x - 24 - (4 + scheme.extra - pip) * 15, y + 79, 11, 18)
		draw_rect(spot.grow(2), BLACK)
		draw_rect(spot, Color("46505e") if pip >= scheme.stops else HEAT[2] if pip >= 5 else Color("35e06a"))


## Choice B: where the rival's play would land, in the offense's own words and bar.
func _holds(scheme: Dictionary, area: Rect2, y: float) -> void:
	var play: Dictionary = scheme.holds
	var rules: Dictionary = Rules.PLAYS[play.family]
	var middle := area.get_center().x
	Kit.text(self, Kit.BOLD, "THEIR %s GETS" % Rules.NAMES[play.family], middle, y + 14, 20, QUIET, 0, area.size.x - 12)
	var words := "%d TO %d" % [play.low, play.high]
	var span := Kit.width(lean, words, 34) + 9 + Kit.width(Kit.BOLD, "YARDS", 20)
	_loud(lean, words, middle - span / 2, y + 41, 34, HEAT[2], -1, 9)
	Kit.text(self, Kit.BOLD, "YARDS", middle + span / 2, y + 46, 20, QUIET, 1)
	var bar := Rect2(area.position.x + 42, y + 65, area.size.x - 84, 11)
	var step: float = bar.size.x / (rules.high - rules.low + 1)
	draw_rect(bar.grow(2), BLACK)
	draw_rect(bar, Color("46505e"))
	draw_rect(Rect2(bar.position.x + (play.low - rules.low) * step, bar.position.y - 3, (play.high - play.low + 1) * step, 17), HEAT[2])
	Kit.text(self, Kit.BOLD, str(rules.low), bar.position.x - 9, bar.get_center().y, 20, QUIET, 1)
	Kit.text(self, Kit.BOLD, str(rules.high), bar.end.x + 9, bar.get_center().y, 20, QUIET)
	Kit.text(self, Kit.BOLD, "BEATEN BY", area.position.x + 13, y + 92, 20, QUIET)
	Kit.text(self, Kit.HEAVY, Rules.NAMES[Rules.OPPOSITES[play.family]], area.end.x - 14, y + 92, 20, Color("ff6a5e"), 1, 122)


# -- what happened ---------------------------------------------------------------------------


func _ball(area: Rect2) -> void:
	if not now.has("result") and not now.has("drive"):
		super(area)
		return
	var result: Dictionary = now.get("result", now.get("drive"))
	var y := area.get_center().y
	if now.has("result"):
		draw_rect(area, Color(0, 0, 0, 0.35))
		y = area.end.y - (38 if phone else 46)
	var from := _yard_x(result.from)
	var to := _yard_x(now.spot)
	var way := signf(to - from)
	draw_line(Vector2(from, area.position.y), Vector2(from, area.end.y), Color("59b4ff"), 5)
	var tip := to - way * 32
	if absf(to - from) > 80:  # one solid arrow for the whole gain
		for edge in [6.0, 0.0]:
			var ink: Color = BLACK if edge else HEAT[2]
			draw_line(Vector2(from, y), Vector2(tip - way * 30, y), ink, 16 + edge)
			draw_colored_polygon(PackedVector2Array([Vector2(tip - way * (34 + edge / 2), y - 22 - edge), Vector2(tip + way * edge, y), Vector2(tip - way * (34 + edge / 2), y + 22 + edge)]), ink)
	Kit.football(self, Vector2(to, y), 52)


## The picture of who it was about, filling a panel's left end.
func _star(who: Array, family: int, area: Rect2, wide: float, tall: float) -> void:
	var photo := Rect2(area.position + Vector2(3, 3), Vector2(wide, area.size.y - 6))
	_burst(photo, _color(family))
	_head(who[0], photo.get_center().x - 4, photo.end.y - tall * 0.32, tall, photo.end.y, Rect2(area.position.x + 3, 0, wide + 3, 9999))


func _title(who: Array, family: int, on_defense: bool, middle: float, top: float) -> void:
	_loud(lean, who[1] + " " + who[2], middle, top, _fit(who[1] + " " + who[2], 30, 330), Color.WHITE, 0, 0)
	var color := _color(family)
	var band := Rect2(middle - 155, top + 30, 310, 46)
	_poly(_slant(band, 10), color)
	var name: String = Rules.NAMES[family] + (" D" if on_defense else "")
	var tall := _fit(name, 29, 235)
	var left := middle - (Kit.width(lean, name, tall) + 46) / 2
	if on_defense:
		Kit.shield(self, family, Vector2(left + 18, band.get_center().y), 38, color, Color.WHITE)
	else:
		Kit.symbol(self, family, Vector2(left + 18, band.get_center().y), 34, Color.WHITE, color.darkened(0.5))
	_loud(lean, name, left + 46, band.get_center().y, tall, Color.WHITE, -1, 8)


func _bottom() -> Rect2:
	return Rect2(card_rect(0).position, card_rect(3).end - card_rect(0).position)


func _result(result: Dictionary) -> void:
	var field := _field()
	var big := _fit(result.shout, 104 if phone else 124, field.size.x - 330)
	_loud(lean, result.shout, field.get_center().x, field.position.y + field.size.y * 0.4, big, HEAT[2], 0, 26)
	var area := _bottom()
	_panel(area, FACES[2], 1)
	_star(result.who, result.family, area, 340, 196)
	var middle := area.position.x + 520
	_title(result.who, result.family, result.has("defense"), middle, area.position.y + 42)
	_loud(lean, result.yards, middle, area.position.y + 172, _fit(result.yards, 56, 330), HEAT[2], 0, 0)
	if result.has("defense"):
		Kit.text(self, Kit.BOLD, result.note, middle, area.position.y + 232, 24, Color.WHITE, 0, 330)
	else:
		_loud(lean, result.note, middle, area.position.y + 226, 30, Color.WHITE, 0, 0)
		_perk(result.who, result.perk_on, middle, area.position.y + 278, 330)
	var count: int = result.buttons.size()
	for i in count:
		var tall := 126.0 if count == 2 else 150.0
		var button := Rect2(area.end.x - 296, area.position.y + 26 + i * 142 if count == 2 else area.get_center().y - tall / 2, 268, tall)
		var words: Array = result.buttons[i]
		_panel(button, HEAT[2] if i == 0 else PASSES[2], 1)
		var ink := BLACK if i == 0 else Color.WHITE
		var center := button.get_center()
		Kit.text(self, lean, words[0], center.x + 3, center.y - 14, _fit(words[0], 42, 240), ink, 0)
		Kit.text(self, Kit.BOLD, words[1], center.x + 3, center.y + 28, 24, ink, 0, 250)


## The rival's plays so far this drive, newest last. They run by themselves; SKIP jumps to the drive's end.
func _drive(drive: Dictionary) -> void:
	var area := _bottom()
	_panel(area, FACES[2], 1)
	_star(drive.who, drive.family, area, 250, 150)
	var left := area.position.x + 276
	_loud(lean, "YOUR SCHEME:", left, area.position.y + 34, 26, Color.WHITE, -1, 0)
	var after := left + Kit.width(lean, "YOUR SCHEME:", 26) + 34
	Kit.shield(self, drive.family, Vector2(after, area.position.y + 34), 38, _color(drive.family), Color.WHITE)
	_loud(lean, Rules.NAMES[drive.family] + " D", after + 28, area.position.y + 34, 26, HEAT[2], -1, 0)
	for i in drive.plays.size():
		var play: Array = drive.plays[i]
		var fresh: bool = i == drive.plays.size() - 1
		var row := Rect2(left - 4, area.position.y + 66 + i * 60, area.end.x - left - 14, 52)
		_poly(_cut(row, 10), Color("2c3542") if fresh else Color("1a2029"), HEAT[2] if fresh else Color("1a2029"), 3)
		var y := row.get_center().y
		Kit.text(self, Kit.BOLD, play[0], row.position.x + 18, y, 22, QUIET)
		Kit.symbol(self, play[1], Vector2(row.position.x + 138, y), 30, Color.WHITE, BLACK)
		_loud(lean, Rules.NAMES[play[1]], row.position.x + 162, y, 23, Color.WHITE, -1, 0)
		_loud(lean, play[2], row.position.x + 430, y, 30, HEAT[2], 1, 0)
		if play[3]:
			var chip := Rect2(row.end.x - 238, y - 17, 222, 34)
			_poly(_slant(chip, 6), GOOD if play[3] == "STOPPED!" else BAD)
			_loud(lean, play[3], chip.get_center().x + 3, y, 22, Color.WHITE, 0, 0)
	var skip := Rect2(area.end.x - 218, area.end.y - 66, 196, 48)
	_panel(skip, PASSES[2], 1)
	Kit.text(self, lean, "SKIP", skip.get_center().x + 3, skip.get_center().y, 26, Color.WHITE, 0)
	Kit.text(self, Kit.BOLD, "THEIR PLAYS RUN ON THEIR OWN", left, skip.get_center().y, 22, QUIET)
