extends RefCounted
## Drawing helpers the three looks share: text that reports when it doesn't fit, the four play symbols, shields, and boxes.

const Rules = preload("res://rules/play_rules.gd")
const MEDIUM = preload("res://art/fonts/Block-Medium.ttf")
const BOLD = preload("res://art/fonts/Block-Bold.ttf")
const HEAVY = preload("res://art/fonts/Block-Heavy.ttf")
const PLAYERS := [preload("res://art/players/lineman.png"), preload("res://art/players/running_back.png"),
	preload("res://art/players/quarterback.png"), preload("res://art/players/wide_receiver.png")]
const LEAST_TEXT := 20  # at 1280x720: 15 pixels at 960x540, and 12 points on an iPhone

static var problems := {}
static var heard = null  # a test's list, which then gets every line that is drawn
static var _boxes := {}


static func width(font: Font, words: String, size: int) -> float:
	return font.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x


## Capital letters centered on "middle_y". "side" is -1 (starts at x), 0 (centered on x), or 1 (ends at x).
static func text(on: CanvasItem, font: Font, words: String, x: float, middle_y: float, size: int, color: Color, side := -1, room := 0.0) -> float:
	if heard != null:
		heard.append(words)
	var wide := width(font, words, size)
	if room > 0 and wide > room + 0.5:
		problems["%s: '%s' is %d wide in %d" % [on.name, words, wide, room]] = true
	if size < LEAST_TEXT:
		problems["%s: '%s' is size %d" % [on.name, words, size]] = true
	on.draw_string(font, Vector2(x - wide * (side + 1) / 2.0, middle_y + size * 0.35), words, HORIZONTAL_ALIGNMENT_LEFT, -1, size, color)
	return wide


static func box(on: CanvasItem, rect: Rect2, color: Color, radius := 0.0, border := 0.0, edge := Color.BLACK) -> void:
	var key := [color, radius, border, edge]
	if not _boxes.has(key):
		var style := StyleBoxFlat.new()
		style.bg_color = color
		style.set_corner_radius_all(int(radius))
		style.corner_detail = 8
		style.set_border_width_all(int(border))
		style.border_color = edge
		style.anti_aliasing = false  # the screen's own smoothing does it
		_boxes[key] = style
	on.draw_style_box(_boxes[key], rect)


static func _shape(on: CanvasItem, color: Color, points: Array, center: Vector2, size: float, turn: float) -> void:
	var placed := PackedVector2Array()
	for p in points:
		placed.append(center + (Vector2(p[0], p[1]) - Vector2(16, 16)).rotated(turn) * size / 32.0)
	on.draw_colored_polygon(placed, color)


static func _bar(x: float, y: float, w: float, h: float) -> Array:
	return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]


## Hammer, lightning bolt, target, rocket.
static func symbol(on: CanvasItem, family: int, center: Vector2, size: float, color: Color, detail: Color, flame := Color("ffb52e")) -> void:
	match family:
		Rules.INSIDE_RUN:
			var turn := deg_to_rad(40)
			_shape(on, color, _bar(13.4, 12, 5.8, 20), center, size, turn)
			_shape(on, color, _bar(4, 0, 24.5, 13), center, size, turn)
			for x in [8.0, 22.6]:
				_shape(on, detail, _bar(x, 0, 1.8, 13), center, size, turn)
		Rules.OUTSIDE_RUN:
			_shape(on, color, [[14.5, 0], [26.5, 0], [18.8, 11.5], [27.5, 11.5], [8.5, 32], [13.4, 18], [4.5, 18]], center, size, 0)
		Rules.SHORT_PASS:
			for ring in [[15.5, color], [11.6, detail], [8.2, color], [4.4, detail]]:
				on.draw_circle(center, ring[0] * size / 32.0, ring[1])
		Rules.DEEP_PASS:
			var turn := deg_to_rad(42)
			_shape(on, flame, [[11, 22], [21, 22], [16, 34]], center, size, turn)
			for side in [-1, 1]:
				_shape(on, color, [[16 + side * 5, 11], [16 + side * 12.5, 19.5], [16 + side * 12.5, 27], [16 + side * 5, 21.5]], center, size, turn)
			_shape(on, color, [[16, -2], [19.4, 1.6], [21.4, 6], [22, 11], [22, 22], [10, 22], [10, 11], [10.6, 6], [12.6, 1.6]], center, size, turn)
			on.draw_circle(center + (Vector2(16, 10.5) - Vector2(16, 16)).rotated(turn) * size / 32.0, 3.2 * size / 32.0, detail)


## The scheme that stops a play: its symbol in a shield.
static func shield(on: CanvasItem, family: int, center: Vector2, tall: float, color: Color, face: Color) -> void:
	var points := PackedVector2Array()
	for p in [[0.0, 0.09], [0.28, 0.07], [0.5, 0.0], [0.72, 0.07], [1.0, 0.09], [1.0, 0.48], [0.96, 0.62], [0.87, 0.75], [0.72, 0.88],
			[0.5, 1.0], [0.28, 0.88], [0.13, 0.75], [0.04, 0.62], [0.0, 0.48]]:
		points.append(center + Vector2((p[0] - 0.5) * 0.9, p[1] - 0.5) * tall)
	on.draw_colored_polygon(points, face)
	symbol(on, family, center - Vector2(0, tall * 0.05), tall * 0.56, color, face)


static func player(on: CanvasItem, family: int, feet: Vector2, tall: float, color := Color.WHITE) -> void:
	var art: Texture2D = PLAYERS[family]
	var size := art.get_size() * tall / art.get_height()
	on.draw_texture_rect(art, Rect2(feet - Vector2(size.x / 2, size.y), size), false, color)


## "roll" is how far it has turned round its own length, for a thrown one: laces and seams go over its side and come back.
static func football(on: CanvasItem, center: Vector2, long: float, turn := 0.0, roll := 0.0) -> void:
	var rim := PackedVector2Array()
	for i in 28:
		var a := TAU * i / 28
		rim.append(center + Vector2(cos(a) * long / 2, sin(a) * absf(sin(a)) ** 0.35 * long * 0.31).rotated(turn))
	on.draw_colored_polygon(rim, Color("8a4320"))
	rim.append(rim[0])
	on.draw_polyline(rim, Color("2a130a"), maxf(1.5, long * 0.05))
	if roll:
		for quarter in 4:
			var seam := roll + quarter * PI / 2
			if cos(seam) > 0.1:
				var line := PackedVector2Array()
				for i in range(2, 13):
					var a := PI * i / 14
					line.append(center + Vector2(cos(a) * long / 2, sin(seam) * sin(a) ** 1.35 * long * 0.31).rotated(turn))
				on.draw_polyline(line, Color("5f2c14"), long * 0.045)
	if cos(roll) < 0.1:  # they are on the far side
		return
	var laces := sin(roll) * long * 0.28  # thinner as they go over the edge
	var thin := cos(roll)
	on.draw_line(center + Vector2(-long * 0.2, laces).rotated(turn), center + Vector2(long * 0.2, laces).rotated(turn), Color.WHITE, long * 0.06 * thin)
	for i in 4:
		var x := long * (-0.135 + 0.09 * i)
		on.draw_line(center + Vector2(x, laces - long * 0.08 * thin).rotated(turn), center + Vector2(x, laces + long * 0.08 * thin).rotated(turn), Color.WHITE, long * 0.045)


static func ordinal(down: int) -> String:
	return ["1ST", "2ND", "3RD", "4TH"][down - 1]


## The screen's own size, where it is clear of a phone's notch and home bar, and whether it is a phone. A phone held sideways is laid out less
## tall, so everything is bigger on it.
static func shape(pixels: Vector2) -> Array:
	var on_phone := pixels.x / pixels.y > 1.9
	var whole := Vector2(roundf(640 * pixels.x / pixels.y), 640) if on_phone else Vector2(1280, 720).max(Vector2(roundf(720 * pixels.x / pixels.y), roundf(1280 * pixels.y / pixels.x)))
	return [whole, Rect2(98, 10, whole.x - 196, whole.y - 46) if on_phone else Rect2(Vector2(16, 12), whole - Vector2(32, 28)), on_phone]


## Which of these {rect} a point is on, or -1. On a phone a thumb gets 44 points for each (72 here): past its edges a button still counts, unless
## another is nearer. One with "first" wins over those beside it.
static func touched(all: Array, point: Vector2, on_phone: bool) -> int:
	var best := -1
	var near := INF
	for i in all.size():
		var r: Rect2 = all[i].rect
		var room := (Vector2(72, 72) - r.size).max(Vector2.ZERO) / 2 if on_phone else Vector2.ZERO
		if not r.grow_individual(room.x, room.y, room.x, room.y).has_point(point):
			continue
		var far := -1.0 if all[i].get("first", false) else point.distance_to(point.clamp(r.position, r.end))
		if far < near:
			best = i
			near = far
	return best
