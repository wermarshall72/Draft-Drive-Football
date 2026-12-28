extends "res://looks/look_yours.gd"
## The player's own layout, made tough. Three styles: 0 STEEL (cut metal), 1 STREET (spray paint and concrete), 2 IMPACT (loud arcade).

const HARD := [preload("res://art/tough/lineman.png"), preload("res://art/tough/running_back.png"),
	preload("res://art/tough/quarterback.png"), preload("res://art/tough/wide_receiver.png")]
const EYES := [preload("res://art/tough/lineman-eyes.png"), preload("res://art/tough/running_back-eyes.png"),
	preload("res://art/tough/quarterback-eyes.png"), preload("res://art/tough/wide_receiver-eyes.png")]
const BLACK := Color("07090d")
const HEAT := [Color("d4ff2a"), Color("ff8c1a"), Color("ffd60a")]  # the window's color, and its numbers'
const GOAL := [Color("ffb400"), Color("ffffff"), Color("ffffff")]  # the first-down line
const RUNS := [Color("d01f2e"), Color("e02a1f"), Color("f0201c")]
const PASSES := [Color("1668d8"), Color("1c7fd6"), Color("0c6cf2")]
const FACES := [Color("14181f"), Color("1b1a1d"), Color("0e1016")]
const WEAR := [0.35, 1.0, 0.5]

var style := 0
var eyes := false  # faces showing, not dark visors
var wear := -1.0  # how scuffed everything is; below zero uses the style's own
var lean: FontVariation  # heavy letters leaning forward
var lean_bold: FontVariation


func _ready() -> void:
	lean = _leaning(Kit.HEAVY, [0.22, 0.14, 0.28][style])
	lean_bold = _leaning(Kit.BOLD, [0.22, 0.14, 0.28][style])
	var finish := ColorRect.new()
	finish.set_anchors_preset(PRESET_FULL_RECT)
	finish.mouse_filter = MOUSE_FILTER_IGNORE
	finish.material = ShaderMaterial.new()
	finish.material.shader = preload("res://looks/tough_finish.gdshader")
	finish.material.set_shader_parameter("wear", WEAR[style] if wear < 0 else wear)
	add_child(finish)


func _leaning(font: Font, by: float) -> FontVariation:
	var made := FontVariation.new()
	made.base_font = font
	made.variation_transform = Transform2D(Vector2(1, by), Vector2(0, 1), Vector2.ZERO)
	return made


# -- shapes ----------------------------------------------------------------------------------


func _poly(points: PackedVector2Array, color: Color, edge := Color.TRANSPARENT, width := 0.0) -> void:
	draw_colored_polygon(points, color)
	if width > 0:
		var ring := points.duplicate()
		ring.append(points[0])
		ring.append(points[1])
		draw_polyline(ring, edge, width)


func _cut(r: Rect2, c: float) -> PackedVector2Array:  # two corners sliced off
	return PackedVector2Array([r.position + Vector2(c, 0), Vector2(r.end.x, r.position.y), r.end - Vector2(0, c), r.end - Vector2(c, 0),
		Vector2(r.position.x, r.end.y), r.position + Vector2(0, c)])


func _slant(r: Rect2, by: float) -> PackedVector2Array:
	return PackedVector2Array([r.position + Vector2(by, 0), Vector2(r.end.x + by, r.position.y), r.end, Vector2(r.position.x, r.end.y)])


func _torn(r: Rect2, seed_number: int, by: float) -> PackedVector2Array:  # a ragged edge all round
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_number
	var points := PackedVector2Array()
	var corners := [r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)]
	for side in 4:
		var a: Vector2 = corners[side]
		var b: Vector2 = corners[(side + 1) % 4]
		var out := (b - a).normalized().rotated(-PI / 2)
		var steps := maxi(2, int(a.distance_to(b) / 13))
		for i in steps:
			points.append(a.lerp(b, float(i) / steps) + out * rng.randf_range(-by, by * 0.4))
	return points


func _brush(r: Rect2, color: Color, seed_number: int) -> void:  # a dry paint stroke
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_number
	var rows := int(r.size.y / 5)
	for i in rows:
		var y := r.position.y + r.size.y * i / rows
		var ends := 1.0 - absf(float(i) / rows - 0.5) * 0.35
		var left := r.position.x + rng.randf_range(0, 22) * ends
		var right := r.end.x - rng.randf_range(0, 40) * ends
		var tilt := -r.size.x * 0.025
		draw_colored_polygon(PackedVector2Array([Vector2(left, y), Vector2(right, y + tilt), Vector2(right - 9, y + tilt + 7), Vector2(left + 5, y + 7)]),
			color.darkened(rng.randf_range(0, 0.16)))


func _panel(r: Rect2, color: Color, seed_number := 1, hot := false) -> void:
	var rim: Color = HEAT[style] if hot else [Color("6d7785"), Color("cfc9bd"), Color("ffffff")][style]
	match style:
		0:
			_poly(_cut(Rect2(r.position + Vector2(5, 6), r.size), 16), BLACK)
			_poly(_cut(r, 16), color, rim, 4 if hot else 3)
		1:
			_poly(_torn(Rect2(r.position + Vector2(5, 7), r.size), seed_number, 4), BLACK)
			_poly(_torn(r.grow(3), seed_number + 9, 4), rim)
			_poly(_torn(r, seed_number, 3), color)
		2:
			_poly(_slant(Rect2(r.position + Vector2(6, 8), r.size), 8), BLACK)
			_poly(_slant(r, 8), color, rim, 5 if hot else 3)


func _loud(font: Font, words: String, x: float, y: float, tall: int, color: Color, side := -1, edge := 8) -> void:  # letters with a black edge
	var wide := Kit.width(font, words, tall)
	draw_string_outline(font, Vector2(x - wide * (side + 1) / 2.0, y + tall * 0.35), words, HORIZONTAL_ALIGNMENT_LEFT, -1, tall, edge, BLACK)
	Kit.text(self, font, words, x, y, tall, color, side)


# -- the screen ------------------------------------------------------------------------------


func _team(side: int) -> Color:
	return [Color("1c2f8f"), Color("a81f22")][side]


func _draw() -> void:
	_turf()
	_score({})
	_grass({})
	_button()
	for i in 4:
		if i != picked:
			_card(i, {})
	if picked >= 0:
		_card(picked, {})
		_matrix(now.hand[picked], {})


## Behind everything: a dark field's lines, hash marks, and numbers.
func _turf() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color("0b2417"))
	var step := size.x / 10.0
	for i in 11:
		if i % 2 == 0:
			draw_rect(Rect2(i * step, 0, step, size.y), Color("0e2b1c"))
	var chalk := Color(0.75, 0.92, 0.8, 0.3)
	for i in 11:
		draw_line(Vector2(i * step, 0), Vector2(i * step, size.y), chalk, 4)
		for j in range(1, 5):
			for y in [size.y * 0.13, size.y * 0.54, size.y * 0.7, size.y * 0.86]:
				draw_line(Vector2((i + j / 5.0) * step, y), Vector2((i + j / 5.0) * step, y + 13), chalk, 3)
	draw_line(Vector2(0, size.y - 7), Vector2(size.x, size.y - 7), chalk, 7)
	draw_line(Vector2(0, 7), Vector2(size.x, 7), chalk, 7)


func _score(_c: Dictionary) -> void:
	var tall := 50.0 if phone else 60.0
	var wide := 384.0
	for side in 2:
		var area := Rect2(safe.position.x if side == 0 else safe.end.x - wide - 8, safe.position.y, wide, tall)
		_panel(area, _team(side).darkened(0.15), 30 + side)
		var mid := area.get_center().y
		var out := area.position.x + 22 if side == 0 else area.end.x - 20
		var score := area.end.x - 26 if side == 0 else area.position.x + 26
		var plate := Rect2(area.end.x - 86 if side == 0 else area.position.x + 4, area.position.y + 4, 82, tall - 8)
		if style == 1:
			_brush(plate, BLACK, 60 + side)
		else:
			_poly(_slant(plate.grow_individual(-6, 0, -6, 0), 10), BLACK)
		_loud(lean, [now.you, now.rival][side], out, mid, 34, Color.WHITE, -1 if side == 0 else 1)
		_loud(lean, str(now.score[side]), plate.get_center().x, mid, 46, Color.WHITE, 0)
		if side == 0:
			Kit.football(self, Vector2(area.position.x + 56 + Kit.width(lean, now.you, 34), mid), 36, -0.3)
	var middle := safe.get_center().x
	_loud(lean, "%s & %d" % [Kit.ordinal(now.down), now.to_go], middle, safe.position.y + tall * 0.33, 36 if phone else 42, HEAT[style] if style != 1 else Color.WHITE, 0, 10)
	_loud(Kit.BOLD, "%s  %s" % [now.half, now.clock], middle, safe.position.y + tall * 0.88, 21, Color("dfe6df"), 0, 6)


func _grass(_c: Dictionary) -> void:
	var area := _field()
	var frame: Color = [Color("6d7785"), Color("cfc9bd"), Color("ffffff")][style]
	draw_rect(Rect2(area.position + Vector2(6, 7), area.size), BLACK)
	var green: Color = [Color("21693a"), Color("2b5f38"), Color("1f7a38")][style]
	draw_rect(area, green)
	var zone := 116.0
	for ten in 10:
		if ten % 2 == 1:
			draw_rect(Rect2(_yard_x(ten * 10), area.position.y, _yard_x(10) - _yard_x(0), area.size.y), green.darkened(0.2))
	if picked >= 0:
		var card: Dictionary = now.hand[picked]
		var left := _yard_x(now.spot + card.low - 0.5)
		draw_rect(Rect2(left, area.position.y, _yard_x(now.spot + card.high + 0.5) - left, area.size.y), Color(HEAT[style], 0.85))
	var chalk := Color(1, 1, 1, 0.8)
	for yard in range(1, 100):
		var at := _yard_x(yard)
		if yard % 5 == 0:
			draw_line(Vector2(at, area.position.y), Vector2(at, area.end.y), Color(1, 1, 1, 0.7 if yard % 10 == 0 else 0.38), 3)
		else:
			for y in [0.02, 0.36, 0.6, 0.94]:
				draw_line(Vector2(at, area.position.y + area.size.y * y), Vector2(at, area.position.y + area.size.y * y + 9), Color(1, 1, 1, 0.4), 2)
		if yard % 10 == 0:
			var number := str(yard if yard <= 50 else 100 - yard)
			for y in [area.position.y + area.size.y * 0.19, area.end.y - area.size.y * 0.19]:
				Kit.text(self, Kit.HEAVY, number[0], at - 5, y, 42, chalk, 1)
				Kit.text(self, Kit.HEAVY, "0", at + 5, y, 42, chalk)
				if number != "50":
					var way := -1.0 if yard < 50 else 1.0
					var tip := at + way * (Kit.width(Kit.HEAVY, number[0] if yard < 50 else "0", 42) + 21)
					draw_colored_polygon(PackedVector2Array([Vector2(tip, y), Vector2(tip - way * 10, y - 7), Vector2(tip - way * 10, y + 7)]), chalk)
	for side in 2:
		var end := Rect2(area.position.x if side == 0 else area.end.x - zone, area.position.y, zone, area.size.y)
		draw_rect(end, _team(side))
		for i in range(-3, 9):  # hard diagonal slashes, kept inside the end zone
			var slash := PackedVector2Array([Vector2(end.position.x, end.position.y + i * 44 + 96), Vector2(end.end.x, end.position.y + i * 44),
				Vector2(end.end.x, end.position.y + i * 44 + 20), Vector2(end.position.x, end.position.y + i * 44 + 116)])
			for piece in Geometry2D.intersect_polygons(slash, PackedVector2Array([end.position, Vector2(end.end.x, end.position.y), end.end, Vector2(end.position.x, end.end.y)])):
				draw_colored_polygon(piece, _team(side).darkened(0.4))
		var line := end.end.x if side == 0 else end.position.x
		draw_line(Vector2(line, end.position.y), Vector2(line, end.end.y), Color.WHITE, 6)
		draw_set_transform(end.get_center(), -PI / 2 if side == 0 else PI / 2)
		var name: String = [now.you, now.rival][side]
		var big := 58 if not phone else 46
		while Kit.width(lean, name, big) > end.size.y - 26:
			big -= 1
		_loud(lean, name, 0, 0, big, Color.WHITE, 0, 12)
		draw_set_transform(Vector2.ZERO)
	_ball(area)
	draw_rect(area, BLACK, false, 8)
	draw_rect(area.grow(2), frame, false, 3)


func _ball(area: Rect2) -> void:
	var ball := _yard_x(now.spot)
	var goal := _yard_x(now.spot + now.to_go)
	draw_line(Vector2(ball, area.position.y), Vector2(ball, area.end.y), Color("59b4ff"), 5)
	draw_line(Vector2(goal, area.position.y), Vector2(goal, area.end.y), BLACK, 10)
	draw_line(Vector2(goal, area.position.y), Vector2(goal, area.end.y), GOAL[style], 5)
	Kit.football(self, Vector2(ball, area.get_center().y), 52)


func _button() -> void:
	var area := Rect2(safe.position.x - (14 if phone else 0), safe.end.y - 58, 102 if phone else 112, 50)
	_panel(area, Color("2a313c") if style != 2 else PASSES[2], 77)
	Kit.text(self, Kit.BOLD, "PLAYBOOK", area.get_center().x + (3 if style == 2 else 0), area.get_center().y, 20, Color.WHITE, 0, area.size.x - 6)


## A player from the waist up, his feet cropped away, so he fills the card.
func _bust(family: int, middle: float, bottom: float, tall: float, part: float) -> void:
	var art: Texture2D = (EYES if eyes else HARD)[family]
	var from := Vector2(art.get_width(), art.get_height() * part)
	var wide := tall * from.x / from.y
	var kept := 0.8 if family == Rules.SHORT_PASS and style > 0 else 1.0  # the passer's far hand stays off the next card
	draw_texture_rect_region(art, Rect2(middle - wide / 2, bottom - tall, wide * kept, tall), Rect2(Vector2.ZERO, Vector2(from.x * kept, from.y)))


func _card(index: int, _c: Dictionary) -> void:
	var card: Dictionary = now.hand[index]
	var play: Dictionary = Rules.PLAYS[card.family]
	var color: Color = RUNS[style] if Rules.is_run(card.family) else PASSES[style]
	var hot := index == picked
	var area := card_rect(index)
	draw_set_transform(Vector2(0, -12) * lift[index])
	_panel(area, FACES[style], 100 + index * 7, hot)
	var x := area.position.x
	var middle := area.get_center().x
	var photo := Rect2(area.position + Vector2(3, 3), Vector2(area.size.x - 6, 136))
	var name_y := area.position.y + 23.0
	var aside: float = [-26, -6, [10, 14, 14][style], -22][card.family]  # clear of the power box
	var part: float = [0.86, 0.62, 0.60, 0.60][card.family]
	match style:
		0:
			_poly(_cut(Rect2(photo.position, photo.size), 14), color.darkened(0.55))
			for i in 4:  # shafts of light on metal
				var at := photo.position.x + 40 + i * 50
				draw_colored_polygon(PackedVector2Array([Vector2(at + 34, photo.position.y + 38), Vector2(at + 34 + [26, 10, 20, 6][i], photo.position.y + 38),
					Vector2(at - 20 + [26, 10, 20, 6][i], photo.end.y), Vector2(at - 20, photo.end.y)]), color.darkened(0.2))
			_bust(card.family, middle + aside, photo.end.y, 104, part)
			_poly(_cut(Rect2(photo.position, Vector2(photo.size.x, 39)), 14), color)
			draw_rect(Rect2(photo.position.x, photo.position.y + 39, photo.size.x, 3), Color(1, 1, 1, 0.85))
			_loud(lean, Rules.NAMES[card.family], middle, name_y, 28, Color.WHITE, 0, 6)
		1:
			_brush(Rect2(photo.position + Vector2(2, 26), Vector2(photo.size.x + 4, 96)), color, 200 + index)
			var rng := RandomNumberGenerator.new()
			rng.seed = 40 + index
			for i in 26:  # spray
				draw_circle(photo.position + Vector2(rng.randf_range(6, photo.size.x - 6), rng.randf_range(8, 122)), rng.randf_range(0.8, 3.4), color)
			_bust(card.family, middle + aside, photo.end.y - 3, 130, part)
			_poly(_torn(Rect2(photo.position.x - 6, photo.end.y - 33, photo.size.x + 12, 36), 300 + index, 4), Color("e9e4d8"))
			name_y = photo.end.y - 15
			Kit.text(self, lean, Rules.NAMES[card.family], middle, name_y, 29, BLACK, 0)
		2:
			var back := PackedVector2Array([photo.position + Vector2(8, 2), Vector2(photo.end.x + 7, photo.position.y + 2), Vector2(photo.end.x + 3, photo.end.y), Vector2(photo.position.x + 4, photo.end.y)])
			draw_colored_polygon(back, color.darkened(0.25))
			var burst := Vector2(middle - 8, photo.position.y + 78)
			for i in 18:  # speed lines, kept inside the picture
				var a := TAU * i / 18
				var ray := PackedVector2Array([burst, burst + Vector2.from_angle(a) * 260, burst + Vector2.from_angle(a + 0.17) * 260])
				for piece in Geometry2D.intersect_polygons(ray, back):
					draw_colored_polygon(piece, color.lightened(0.16))
			_bust(card.family, middle + aside, photo.end.y - 4, 156, part)  # his helmet breaks out of the card
			var band := Rect2(x - 7, photo.end.y - 34, area.size.x + 10, 38)
			_poly(_slant(band, 10), BLACK)
			_poly(_slant(band.grow_individual(-4, -4, -4, -4), 9), color)
			name_y = photo.end.y - 15
			_loud(lean, Rules.NAMES[card.family], middle + 2, name_y, 31, Color.WHITE, 0, 9)
	var top := photo.position.y + (42 if style == 0 else 4)
	var mark := 28.0 if card.family == Rules.SHORT_PASS else 32.0
	Kit.symbol(self, card.family, Vector2(x + 23, top + 21), mark + 2, BLACK, BLACK, BLACK)
	Kit.symbol(self, card.family, Vector2(x + 21, top + 19), mark, Color.WHITE, color.darkened(0.5))
	var tired: bool = card.power < card.full_power
	var chip := Rect2(area.end.x - 68, top, 65, 48)
	if style == 0:
		draw_colored_polygon(PackedVector2Array([chip.position + Vector2(12, 0), Vector2(chip.end.x, top), chip.end, Vector2(chip.position.x, chip.end.y)]), BLACK)
	else:
		_poly(_torn(chip, 400 + index, 3) if style == 1 else _slant(chip, 5), BLACK)
	Kit.text(self, Kit.BOLD, Rules.LEADS[card.family], chip.get_center().x + 4, top + 13, 20, Color.WHITE, 0)
	Kit.text(self, lean, str(card.power), chip.get_center().x + 3, top + 34, 30, Color("ff5a4d") if tired else Color.WHITE, 0)
	var low := photo.end.y - (4 if style == 0 else 38)
	for good in 2:
		var scheme: int = Rules.OPPOSITES[card.family] if good == 1 else card.family
		var tile := Rect2(x + 7 if good == 1 else area.end.x - 41, low - 38, 34, 37)
		_poly(_cut(tile.grow(2), 8), BLACK)
		_poly(_cut(tile, 7), Color("1f9d4d") if good == 1 else Color("d3221f"), Color.WHITE, 2)
		Kit.shield(self, scheme, tile.get_center(), 30, RUNS[style] if Rules.is_run(scheme) else PASSES[style], Color.WHITE)
	# where it lands
	var y := photo.end.y + 4
	var words := "%d TO %d" % [card.low, card.high]
	var span := Kit.width(lean, words, 47) + 9 + Kit.width(lean_bold, "YARDS", 20)
	var left := middle - span / 2
	_loud(lean, words, left, y + 23, 47, HEAT[style], -1, 9)
	Kit.text(self, lean_bold, "YARDS", left + span, y + 31, 20, Color("c3cad3"), 1)
	var bar := Rect2(x + 42, y + 49, area.size.x - 84, 15)
	draw_rect(bar.grow(3), BLACK)
	draw_rect(bar, Color("3a424e"))
	var step: float = bar.size.x / (play.high - play.low + 1)
	var window := Rect2(bar.position.x + (card.low - play.low) * step, bar.position.y - 5, (card.high - card.low + 1) * step, 25)
	draw_rect(window.grow(3), BLACK)
	draw_rect(window, HEAT[style])
	draw_rect(Rect2(window.position, Vector2(window.size.x, 7)), HEAT[style].lightened(0.45))
	Kit.text(self, Kit.BOLD, str(play.low), bar.position.x - 9, bar.get_center().y, 20, Color("c3cad3"), 1)
	Kit.text(self, Kit.BOLD, str(play.high), bar.end.x + 9, bar.get_center().y, 20, Color("c3cad3"))
	var rows := chances(card)
	for i in rows.size():
		var line := y + 82 + i * 19.5
		Kit.text(self, Kit.MEDIUM, rows[i][0], x + 14, line, 20, Color("c3cad3"))
		Kit.text(self, Kit.HEAVY, "%d%%" % rows[i][1], area.end.x - 46, line, 21, Color.WHITE, 1)
	for pip in 4:
		var spot := Rect2(area.end.x - 34, y + 120 - pip * 14.5, 20, 11)
		draw_rect(spot.grow(2), BLACK)
		draw_rect(spot, Color("3a424e"))
		draw_rect(Rect2(spot.position, Vector2(20 * clampf(card.half_bars / 2.0 - pip, 0, 1), 11)), Color("35d063"))
	if card.effect:
		var band := Rect2(x + 3, area.end.y - 45, area.size.x - 6, 42)
		var lit: bool = card.effect_on
		var paint := Color("eef1f4") if lit else Color("4b535f")
		match style:
			0: _poly(PackedVector2Array([band.position, Vector2(band.end.x, band.position.y), band.end - Vector2(0, 12), band.end - Vector2(12, 0), Vector2(band.position.x, band.end.y)]), paint)
			1: _poly(_torn(band.grow_individual(3, 0, 3, 0), 500 + index, 3), HEAT[1] if lit else paint)
			2: draw_colored_polygon(PackedVector2Array([band.position + Vector2(1, 0), Vector2(band.end.x + 2, band.position.y), band.end, Vector2(band.position.x, band.end.y)]), HEAT[2] if lit else paint)
		var ink := BLACK if lit else Color.WHITE
		Kit.text(self, lean, card.effect, middle, band.position.y + 12, 21, ink, 0)
		Kit.text(self, Kit.BOLD, Rules.effect_line(card.family, card.effect), middle, band.position.y + 31, 20, ink, 0, band.size.x - 4)
	draw_set_transform(Vector2.ZERO)


func _matrix(card: Dictionary, _c: Dictionary) -> void:
	var over := card_rect(picked)
	var wide := 352.0
	var tall := 184.0
	var area := Rect2(clampf(over.get_center().x - wide / 2, safe.position.x + 4, safe.end.x - wide - 4), over.position.y - 22 - tall, wide, tall)
	var from := _yard_x(now.spot) - 36
	var to := _yard_x(now.spot + card.high + 0.5) + 12
	if area.position.x < to and area.end.x > from:
		var left := from - wide - 6
		var go_left := left >= safe.position.x and (area.position.x - left < to - area.position.x or to + wide > safe.end.x - 4)
		area.position.x = left if go_left else to
	_panel(area, FACES[style], 55, true)
	var play: Dictionary = Rules.PLAYS[card.family]
	var lines := ["BIG PLAY %d%%: %d TO %d MORE YARDS" % [card.big_play, play.big_yards[0], play.big_yards[1]],
		"%s %d%%: LOSE %d TO %d YARDS" % ["LOSS" if Rules.is_run(card.family) else "SACK", card.loss, play.loss_yards[0], play.loss_yards[1]], "USES %d SECONDS" % card.seconds]
	for i in 3:
		Kit.text(self, Kit.BOLD, lines[i], area.get_center().x + 3, area.position.y + 18 + i * 21, 20, Color.WHITE, 0, wide - 16)
	var cell := Vector2((wide - 24) / 2, 50)
	for scheme in 4:
		var rating := Rules.play_rating(card.family, scheme)
		var spot := Rect2(area.position + Vector2(10 + (scheme % 2) * (cell.x + 4), 74 + (scheme / 2) * (cell.y + 4)), cell)
		_poly(_cut(spot, 9), {GOOD = Color("1b8a43"), BAD = Color("c01f1c"), OK = Color("4a535f")}[rating])
		Kit.shield(self, scheme, spot.position + Vector2(22, 25), 35, RUNS[style] if Rules.is_run(scheme) else PASSES[style], Color.WHITE)
		Kit.text(self, lean, rating, spot.position.x + 43, spot.position.y + 14, 23, Color.WHITE)
		Kit.text(self, Kit.MEDIUM, Rules.NAMES[scheme] + " D", spot.position.x + 43, spot.position.y + 36, 20, Color.WHITE, -1, cell.x - 44)
