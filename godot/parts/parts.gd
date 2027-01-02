extends Control
## Every part the match is drawn from, once: field, score, cards, matrix, buttons, and panels (parts_page.gd shows them all).
## A part is given what to show and draws it; it knows no rules and keeps no state. "paint" is what this layer draws.

const Kit = preload("res://parts/kit.gd")
const Faces = preload("res://parts/faces.gd")
const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const SPUR = preload("res://art/fonts/Wide-Spur.ttf")

const BLACK := Color("07090d")
const FACE := Color("323940")  # what holds things
const TILE_GRAY := Color("454f57")  # a card, row, or tile on it
const WELL := Color("1e2327")  # sunk in: bars, stats, empty places
const INK := Color("0e1016")
const GOLD := Color("ffd60a")
const RED := Color("f0201c")
const BLUE := Color("0c6cf2")
const GOOD := Color("1b9a49")
const BAD := Color("d0231f")
const GRAY := Color("525c6b")
const QUIET := Color("dde3ea")
const TIRED := Color("ff6a5e")
const BAR := Color("46505e")
const BARS := Color("35e06a")
const LINE := Color("59b4ff")
const YOU := Color("2340c4")
const RATINGS := {"GOOD": GOOD, "BAD": BAD, "OK": GRAY}
const CARD := Vector2(200, 326)
const BETWEEN := 12.0  # two cards
const BESIDE := 14.0  # the cards and what stands beside them
const PILES := 160.0  # how wide the deck and the discard pile are, left of the cards. The coaches get the rest, right of them
const TIRING := [Color("f0332c"), Color("ff8c1a"), Color("ffd60a"), Color("35e06a")]  # one bar of stamina left, two, three, and full
const ZONE := 116.0  # an end zone's width

## Each head coach's picture, where it has another name.
const COACHES := {"RUN HEAVY": "ground_and_pound", "PASS HEAVY": "air_raid", "MANY PLAYS": "option_spread", "SAME PLAY": "pro_style", "4TH DOWN": "fourth_down",
	"RUN WALL": "pressure_blitz", "PASS WALL": "coverage", "NEW DEFENSE": "balanced", "SAME DEFENSE": "run_stop", "TAKEAWAYS": "ball_hawk"}

static var lean: FontVariation  # the big letters, leaning forward
static var _heads := {}

var safe := Rect2()  # clear of a phone's notch and home bar
var phone := false
var paint := Callable()


func _init(what := Callable()) -> void:
	paint = what
	mouse_filter = MOUSE_FILTER_IGNORE
	if lean == null:
		lean = FontVariation.new()
		lean.base_font = SPUR
		lean.variation_transform = Transform2D(Vector2(1, 0.16), Vector2(0, 1), Vector2.ZERO)


func fit_to(whole: Vector2, area: Rect2, on_phone: bool) -> void:
	size = whole
	safe = area
	phone = on_phone
	queue_redraw()


func _draw() -> void:
	if paint.is_valid():
		paint.call(self)


# -- where things go -------------------------------------------------------------------------


func left_edge() -> float:
	return safe.position.x - (14 if phone else 0)


func right_edge() -> float:
	return safe.end.x + (12 if phone else -4)


func pile_wide() -> float:
	return PILES - (12 if phone else 0)


## The room four cards take, between the piles and the coaches. Everything that isn't a card stands here too.
func bottom_rect() -> Rect2:
	return Rect2(left_edge() + pile_wide() + BESIDE, safe.end.y - CARD.y - 4, 4 * CARD.x + 3 * BETWEEN, CARD.y)


## Among "count" cards, in the middle of that room.
func card_rect(index: int, count := 4) -> Rect2:
	var area := bottom_rect()
	var step := CARD.x + BETWEEN
	return Rect2(Vector2(area.get_center().x - (count * step - BETWEEN) / 2 + index * step, area.position.y), CARD)


func playbook_rect() -> Rect2:
	var tall := 62.0 if phone else 52.0
	return Rect2(left_edge(), bottom_rect().end.y - tall, minf(pile_wide() - 8, 148), tall)


func _piles_rect() -> Rect2:
	var top := bottom_rect().position.y
	return Rect2(left_edge(), top, pile_wide(), playbook_rect().position.y - 10 - top)


func deck_rect() -> Rect2:
	var area := _piles_rect()
	return Rect2(area.position, Vector2(area.size.x - 8, (area.size.y - 10) * 0.48))


## The whole plate can be pressed.
func discard_rect() -> Rect2:
	var area := _piles_rect()
	var top := deck_rect().end.y + 10
	return Rect2(area.position.x, top, area.size.x - 8, area.end.y - top)


## Right of the cards: two head coaches side by side, and under them up to five assistant coaches, one to a row as in the shop.
func coach_rect(index: int, head: bool) -> Rect2:
	var left := bottom_rect().end.x + BESIDE
	var area := Rect2(left, bottom_rect().position.y, right_edge() - left, CARD.y)
	if head:
		var wide := (area.size.x - 6) / 2
		return Rect2(area.position.x + index * (wide + 6), area.position.y, wide, 102)
	var row := (area.size.y - 110 - 4 * 4) / 5
	return Rect2(area.position.x, area.position.y + 110 + index * (row + 4), area.size.x, row)


## The kicks stand in the end zone they are aimed at (its name makes room), bottom first.
func kick_rect(tall: float, from_bottom: float) -> Rect2:
	var area := field_rect()
	return Rect2(area.end.x - ZONE + 6, area.end.y - 10 - from_bottom - tall, ZONE - 22, tall)


## A Challenge that can still be played while you choose a scheme, small, where a kick would be.
func spare_rect() -> Rect2:
	return kick_rect(minf(field_rect().size.y - 24, 150), 0)


## What happened takes three cards' room when a Challenge stands beside it, in the fourth place.
func result_rect(beside := false) -> Rect2:
	return bottom_rect().grow_individual(0, 0, -CARD.x - BETWEEN - 4 if beside else 0.0, 0)


## A panel's buttons: one large, or two.
func answer_rect(index: int, count: int, beside := false) -> Rect2:
	var area := result_rect(beside)
	if beside:
		var room := Rect2(area.position.x + area.size.x * 0.37 + 14, area.position.y + 158, area.size.x * 0.63 - 34, 112)
		var wide := (room.size.x - 14 * (count - 1)) / count
		return Rect2(room.position.x + index * (wide + 14), room.position.y, wide, room.size.y)
	if count == 1:
		return Rect2(area.end.x - 262, area.get_center().y - 75, 242, 150)
	return Rect2(area.end.x - 262, area.position.y + 26 + index * 142, 242, 126)


func skip_rect() -> Rect2:
	var area := bottom_rect()
	return Rect2(area.end.x - 190, area.end.y - 66, 170, 50)


func field_rect() -> Rect2:
	var top := safe.position.y + (60 if phone else 74)
	return Rect2(safe.position.x, top, safe.size.x - 4, bottom_rect().position.y - top - 16)


## "yard" is from your own goal line, whoever has the ball.
func yard_x(yard: float) -> float:
	var area := field_rect()
	return area.position.x + ZONE + yard * (area.size.x - 2 * ZONE) / 100.0


## Two bars beside your score, on every view.
func pause_rect() -> Rect2:
	return Rect2(safe.position.x + 404, safe.position.y + (2 if phone else 6), 46, 46)


# -- shapes and letters ----------------------------------------------------------------------


## Everything for your offense is red, and everything for your defense is blue.
static func side_color(defense: bool) -> Color:
	return BLUE if defense else RED


## One flat color behind a player, coach, or card.
static func flat(color: Color) -> Color:
	return color.darkened(0.38) if color in [RED, BLUE] else color.darkened(0.2)


func cut(r: Rect2, c: float) -> PackedVector2Array:  # two corners sliced off
	return PackedVector2Array([r.position + Vector2(c, 0), Vector2(r.end.x, r.position.y), r.end - Vector2(0, c), r.end - Vector2(c, 0),
		Vector2(r.position.x, r.end.y), r.position + Vector2(0, c)])


func slant(r: Rect2, by: float) -> PackedVector2Array:
	return PackedVector2Array([r.position + Vector2(by, 0), Vector2(r.end.x + by, r.position.y), r.end, Vector2(r.position.x, r.end.y)])


func poly(points: PackedVector2Array, color: Color, edge := Color.TRANSPARENT, width := 0.0) -> void:
	draw_colored_polygon(points, color)
	if width > 0:
		var ring := points.duplicate()
		ring.append(points[0])
		ring.append(points[1])
		draw_polyline(ring, edge, width)


func panel(r: Rect2, color := FACE, hot := false) -> void:
	poly(slant(Rect2(r.position + Vector2(6, 8), r.size), 8), BLACK)
	poly(slant(r, 8), color, GOLD if hot else Color.WHITE, 5 if hot else 3)


## The largest size, up to the one asked for, that fits.
static func fit(words: String, tall: int, room: float) -> int:
	while tall > 20 and Kit.width(lean, words, tall) > room:
		tall -= 1
	return tall


## Words on one line, squeezed sideways when they are too wide: only so far that they stay easy to read.
func squeeze(font: Font, words: String, middle: float, y: float, tall: int, color: Color, room: float) -> void:
	var by := clampf(room / Kit.width(font, words, tall), 0.7, 1.0)
	draw_set_transform(Vector2(middle, y), 0, Vector2(by, 1))
	Kit.text(self, font, words, 0, 0, tall, color, 0, room / by)
	draw_set_transform(Vector2.ZERO)


## The same from any side, with a black edge if it has one. Words that would get too thin are reported.
func tight(font: Font, words: String, x: float, y: float, tall: int, color: Color, room: float, side := -1, edge := 0) -> void:
	var wide := Kit.width(font, words, tall)
	var by := minf(1, room / wide)
	if by < 0.7:
		Kit.problems["%s: '%s' squeezed to %.2f" % [name, words, by]] = true
	draw_set_transform(Vector2(x, y), 0, Vector2(by, 1))
	loud(words, 0, 0, tall, color, side, edge, font)
	draw_set_transform(Vector2.ZERO)


## As few lines as "room" allows.
static func break_lines(font: Font, words: String, tall: int, room: float) -> Array:
	var lines := [""]
	for word in words.split(" "):
		var longer: String = (lines[-1] + " " + word).strip_edges()
		if lines[-1] and Kit.width(font, longer, tall) > room:
			lines.append(word)
		else:
			lines[-1] = longer
	return lines


## Letters with a black edge. With "room", it is reported when they are wider.
func loud(words: String, x: float, y: float, tall: int, color := Color.WHITE, side := -1, edge := 8, font: Font = lean, room := 0.0) -> void:
	var wide := Kit.width(font, words, tall)
	if edge:
		draw_string_outline(font, Vector2(x - wide * (side + 1) / 2.0, y + tall * 0.35), words, HORIZONTAL_ALIGNMENT_LEFT, -1, tall, edge, BLACK)
	Kit.text(self, font, words, x, y, tall, color, side, room)


## A slanted label with words in it.
func chip(r: Rect2, words: String, color: Color, tall := 22) -> void:
	poly(slant(r, 6), color)
	Kit.text(self, lean, words, r.get_center().x + 3, r.get_center().y, fit(words, tall, r.size.x - 12), Color.WHITE, 0, r.size.x)


func right_arrow(center: Vector2, tall: float, color := GOLD) -> void:
	draw_colored_polygon(PackedVector2Array([center + Vector2(tall * 0.5, 0), center + Vector2(-tall * 0.4, tall * 0.55), center + Vector2(-tall * 0.4, -tall * 0.55)]), color)


## {id, rect, words: [line, ...], small: words under them, gold: the main choice}
func button(what: Dictionary, hot := false, down := false) -> void:
	var r: Rect2 = what.rect
	if down:
		r.position += Vector2(3, 4)
	elif hot:
		r.position -= Vector2(2, 3)
	if what.id == "pause":
		poly(cut(r, 8), BLUE.lightened(0.18) if hot else BLUE, Color.WHITE, 3)
		for side in [-1, 1]:
			draw_rect(Rect2(r.get_center() + Vector2(side * 7 - 3.5, -11), Vector2(7, 22)), Color.WHITE)
		return
	var gold: bool = what.get("gold", false)
	var ink := BLACK if gold else Color.WHITE
	var color := GOLD if gold else BLUE
	panel(r, color.lightened(0.18) if hot else color)
	var middle := r.get_center() + Vector2(3, 0)
	var small: String = what.get("small", "")
	if r.size.y >= 110:
		Kit.text(self, lean, what.words[0], middle.x, middle.y - (14 if small else 0), fit(what.words[0], 42, r.size.x - 28), ink, 0)
		tight(Kit.BOLD, small, middle.x, middle.y + 28, 24 if r.size.x > 200 else 21, ink, r.size.x - 16, 0)
		return
	var lines: Array = what.words
	var top := middle.y - (lines.size() - 1) * 10.5 - (15 if small else 0)
	for i in lines.size():
		if lines.size() == 1 and r.size.x > 150:
			Kit.text(self, lean, lines[0], middle.x, top, 26, ink, 0, r.size.x)
		else:
			Kit.text(self, Kit.BOLD, lines[i], middle.x, top + i * 21, 22 if r.size.x < 101 and Kit.width(Kit.BOLD, lines[i], 22) < r.size.x - 6 else 20, ink, 0, r.size.x)
	if small:
		Kit.text(self, lean, small, middle.x, r.end.y - 22, 26, GOLD, 0, r.size.x)


# -- the field -------------------------------------------------------------------------------


## Every screen's back: the first game's quiet stripes.
func turf() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color("28523a"))
	var step := size.x / 16.0
	for i in range(0, 16, 2):
		draw_rect(Rect2(i * step, 0, step, size.y), Color("2c583e"))
		draw_line(Vector2(i * step, 0), Vector2(i * step, size.y), Color("356247"), 2)
	for i in 64:
		for y in [2.0, size.y - 8]:
			draw_line(Vector2(i * step / 4, y), Vector2(i * step / 4, y + 6), Color("356247"), 2)


## "teams" is [[name, color], [name, color]], you first. "has_ball" is a side, or -1.
func score(teams: Array, points: Array, has_ball: int, headline: String, clock: String) -> void:
	var tall := 50.0 if phone else 60.0
	var wide := 384.0
	for side in 2:
		var area := Rect2(safe.position.x if side == 0 else safe.end.x - wide - 8, safe.position.y, wide, tall)
		panel(area, teams[side][1])
		var mid := area.get_center().y
		var plate := Rect2(area.end.x - 92 if side == 0 else area.position.x + 10, area.position.y + 4, 76, tall - 8)
		poly(slant(plate, 8), BLACK)
		loud(str(points[side]), plate.get_center().x + 4, mid, 42, Color.WHITE, 0)
		var name: String = teams[side][0]
		var big := fit(name, 34, 210)
		loud(name, area.position.x + 24 if side == 0 else area.end.x - 18, mid, big, Color.WHITE, -1 if side == 0 else 1)
		if side == has_ball:
			var past := 52 + Kit.width(lean, name, big)
			Kit.football(self, Vector2(area.position.x + past if side == 0 else area.end.x - past + 4, mid), 36, -0.3)
	var middle := safe.get_center().x
	loud(headline, middle, safe.position.y + tall * 0.33, fit(headline, 34 if phone else 38, 2 * (middle - pause_rect().end.x - 12)), GOLD, 0, 10)
	loud(clock, middle, safe.position.y + tall * 0.88, 22, Color.WHITE, 0, 6, Kit.BOLD)


## "their_name" is off while the kicks stand in their end zone.
func grass(teams: Array, their_name := true) -> void:
	var area := field_rect()
	var green := Color("1f7a38")
	draw_rect(Rect2(area.position + Vector2(6, 7), area.size), BLACK)
	draw_rect(area, green)
	for ten in range(1, 10, 2):
		draw_rect(Rect2(yard_x(ten * 10), area.position.y, yard_x(10) - yard_x(0), area.size.y), green.darkened(0.2))
	var chalk := Color(1, 1, 1, 0.8)
	for yard in range(1, 100):
		var at := yard_x(yard)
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
		var end := Rect2(area.position.x if side == 0 else area.end.x - ZONE, area.position.y, ZONE, area.size.y)
		var color: Color = teams[side][1]
		draw_rect(end, color)
		for i in range(-3, 9):
			var slash := PackedVector2Array([Vector2(end.position.x, end.position.y + i * 44 + 96), Vector2(end.end.x, end.position.y + i * 44),
				Vector2(end.end.x, end.position.y + i * 44 + 20), Vector2(end.position.x, end.position.y + i * 44 + 116)])
			for piece in Geometry2D.intersect_polygons(slash, PackedVector2Array([end.position, Vector2(end.end.x, end.position.y), end.end, Vector2(end.position.x, end.end.y)])):
				draw_colored_polygon(piece, color.darkened(0.4))
		var line := end.end.x if side == 0 else end.position.x
		draw_line(Vector2(line, end.position.y), Vector2(line, end.end.y), Color.WHITE, 6)
		draw_set_transform(end.get_center(), -PI / 2 if side == 0 else PI / 2)
		var name: String = teams[side][0]
		if side == 0 or their_name:
			loud(name, 0, 0, fit(name, 46 if phone else 58, end.size.y - 26), Color.WHITE, 0, 12)
		draw_set_transform(Vector2.ZERO)
	draw_rect(area, BLACK, false, 8)
	draw_rect(area.grow(2), Color.WHITE, false, 3)


## Where a play lands, across the whole field.
func field_window(from: float, to: float, strength := 1.0) -> void:
	var area := field_rect().grow(-4)
	var left := yard_x(from)
	draw_rect(Rect2(left, area.position.y, minf(yard_x(to), area.end.x) - left, area.size.y), Color(GOLD, 0.85 * strength))


func field_line(yard: float, color: Color, edged := false) -> void:
	var area := field_rect().grow(-4)
	var x := yard_x(yard)
	if edged:
		draw_line(Vector2(x, area.position.y), Vector2(x, area.end.y), BLACK, 10)
	draw_line(Vector2(x, area.position.y), Vector2(x, area.end.y), color, 5)


## One solid arrow for the whole gain, then the ball. "y" is 0 (top of the field) to 1; "up" lifts a ball in the air.
func ball(from: float, to: float, y := 0.5, up := 0.0, arrow := true) -> void:
	var area := field_rect()
	var at := area.position.y + area.size.y * y
	var a := yard_x(from)
	var b := yard_x(to)
	var way := signf(b - a)
	var tip := b - way * 32
	if arrow and absf(b - a) > 80:
		for edge in [6.0, 0.0]:
			var ink: Color = BLACK if edge else GOLD
			draw_line(Vector2(a, at), Vector2(tip - way * 30, at), ink, 16 + edge)
			draw_colored_polygon(PackedVector2Array([Vector2(tip - way * (34 + edge / 2), at - 22 - edge), Vector2(tip + way * edge, at), Vector2(tip - way * (34 + edge / 2), at + 22 + edge)]), ink)
	elif arrow and absf(b - a) > 6:
		for edge in [6.0, 0.0]:
			draw_line(Vector2(a, at), Vector2(b, at), BLACK if edge else GOLD, 16 + edge)
	if up > 0:
		draw_circle(Vector2(b, at + 8), 12, Color(0, 0, 0, 0.35))
	Kit.football(self, Vector2(b, at - up), 52 + up * 0.2, -0.5 * way if up > 2 else 0.0)


## Big words over the field. "grow" is their size, 1 when settled.
func shout(words: String, color := GOLD, y := 0.4, tall := 0, grow := 1.0) -> void:
	var area := field_rect()
	var big := fit(words, tall if tall else 104 if phone else 124, area.size.x - (330 if tall == 0 else 200))
	draw_set_transform(Vector2(area.get_center().x, area.position.y + area.size.y * y), 0, Vector2.ONE * grow)
	loud(words, 0, 0, big, color, 0, clampi(big / 5, 12, 26))
	draw_set_transform(Vector2.ZERO)


## Asks one question about the rival, on the emptier side of the ball. "labels" are [words, is it about runs]. "short": something stands in the far end zone.
func question(words: String, about: String, labels: Array, ball_yard: float, short := false) -> void:
	var field := field_rect()
	if short:
		field.size.x -= ZONE - 12
	var ball_at := yard_x(ball_yard)
	var on_left := ball_at - field.position.x > field.end.x - ball_at
	var left := field.position.x + 14 if on_left else ball_at + 44
	var right := ball_at - 44 if on_left else field.end.x - 20
	var room := right - left
	var widths := labels.map(func(label): return Kit.width(lean, label[0], 21) + 26)
	var chips: float = widths.reduce(func(a, b): return a + b + 12, 0.0)
	var lead := "THE %s ARE" % about
	if Kit.width(Kit.BOLD, lead, 22) + 12 + chips > room - 44:
		lead = "THEY ARE"
	var wide := Kit.width(Kit.BOLD, lead, 22) + 12 + chips
	var area := Rect2(0, field.get_center().y - 64, minf(maxf(wide + 60, 520), room), 128)
	area.position.x = clampf((left + right - area.size.x) / 2, left, right - area.size.x)
	panel(area)
	var middle := area.get_center().x + 3
	loud(words, middle, area.position.y + 38, fit(words, 46, area.size.x - 40), GOLD, 0, 0)
	var x := middle - wide / 2 + 8
	Kit.text(self, Kit.BOLD, lead, x, area.end.y - 32, 22, Color.WHITE)
	x += Kit.width(Kit.BOLD, lead, 22) + 12
	for i in labels.size():
		chip(Rect2(x, area.end.y - 48, widths[i], 32), labels[i][0], side_color(i == 1), 21)
		x += widths[i] + 12


# -- players ---------------------------------------------------------------------------------


static func face_name(perk: String, defense: bool) -> String:
	if perk == "SURE HANDS":  # borrowed until it has its own
		perk = "BULLDOZER"
	return ("linebacker-" if defense else "close_up-") + perk.to_lower().replace(" ", "_")


## A player's head and shoulders, framed by the face: its middle, chin, and height. Nothing shows past "edge" or "bottom".
func head(name: String, middle: float, chin: float, tall: float, bottom: float, edge: Rect2) -> void:
	if not _heads.has(name):
		_heads[name] = load("res://art/heads/%s.png" % name)
	var art: Texture2D = _heads[name]
	var face: Rect2 = Faces.FACES[name]
	var by := tall / face.size.y
	var top := chin - face.end.y * by
	var kept := minf(art.get_height(), (bottom - top) / by)
	var left := middle - face.get_center().x * by
	var start := maxf(0, (edge.position.x - left) / by)
	var high := maxf(0, (edge.position.y - top) / by)
	var from := Rect2(start, high, minf(art.get_width(), (edge.end.x - left) / by) - start, kept - high)
	draw_texture_rect_region(art, Rect2(Vector2(left, top) + from.position * by, from.size * by), from)


## What a player stands in front of.
func backing(photo: Rect2, color: Color) -> void:
	draw_colored_polygon(PackedVector2Array([photo.position + Vector2(8, 2), Vector2(photo.end.x + 7, photo.position.y + 2), Vector2(photo.end.x + 3, photo.end.y), Vector2(photo.position.x + 4, photo.end.y)]), flat(color))


## A perk's trigger as a tag, gold when it counts right now, then what it does ("chance": what being tired left of it).
func perk_line(perk: String, on: bool, middle: float, y: float, room: float, chance := -1) -> void:
	var when := Perks.when(Perks.PERK, perk)
	var line := Perks.line(Perks.PERK, perk, 0, chance)
	var tag := Kit.width(Kit.BOLD, when, 20) + 14
	var wide := tag + 8 + Kit.width(Kit.BOLD, line, 20)
	var left := middle - wide / 2
	draw_rect(Rect2(left, y - 10, tag, 20), GOLD if on else GRAY)
	Kit.text(self, Kit.BOLD, when, left + 7, y, 20, BLACK if on else Color.WHITE)
	Kit.text(self, Kit.BOLD, line, left + tag + 8, y, 20, Color.WHITE)
	if wide > room:
		Kit.problems["perk line too wide: " + perk] = true


func art(path: String, area: Rect2, tint := Color.WHITE) -> void:  # as large as fits, in the middle
	if not _heads.has(path):
		_heads[path] = load("res://art/%s.png" % path)
	var picture: Texture2D = _heads[path]
	var by := minf(area.size.x / picture.get_width(), area.size.y / picture.get_height())
	var made := picture.get_size() * by
	draw_texture_rect(picture, Rect2(area.get_center() - made / 2, made), false, tint)


# -- stamina, and a play's details -----------------------------------------------------------


## His position, and a defender's power, on the corner of his picture.
func _plate(plate: Rect2, position_name: String, power: String, tired: bool) -> void:
	poly(slant(plate, 5), BLACK)
	Kit.text(self, Kit.BOLD, position_name, plate.get_center().x + 3, plate.position.y + 13, 20, Color.WHITE, 0)
	if power:
		Kit.text(self, lean, power, plate.get_center().x + 1, plate.position.y + 34, 24, TIRED if tired else Color.WHITE, 0)


## Red with one bar left, then orange and yellow, to green when full.
static func stamina_color(left: int) -> Color:
	var at := clampf(float(left) / Rules.BAR - 1, 0, TIRING.size() - 1.001)
	return TIRING[int(at)].lerp(TIRING[int(at) + 1], at - int(at))


## "-25%": what one play takes.
static func takes(uses: int) -> String:
	return "-%d%%" % Rules.percent(uses) if uses else "0%"


## Four bars, filled to exactly what is left. What is between "kept" and "left" is hollow. Somebody with anything left always shows some.
func stamina_bars(from: float, to: float, y: float, left: int, kept: int, tall := 16.0) -> void:
	var pitch := (to - from + 5) / 4
	for bar in 4:
		var whole := Rect2(from + bar * pitch, y - tall / 2, pitch - 5, tall)
		draw_rect(whole.grow(2), BLACK)
		draw_rect(whole, BAR)
		var ends := [kept, left].map(func(some): return maxf(clampf(float(some) / Rules.BAR - bar, 0, 1) * whole.size.x, 2.0 if bar == 0 and some > 0 else 0.0))
		draw_rect(Rect2(whole.position, Vector2(ends[0], tall)), stamina_color(left))
		if ends[1] > ends[0]:
			var gone := Rect2(whole.position + Vector2(ends[0], 0), Vector2(ends[1] - ends[0], tall))
			draw_rect(gone, Color.WHITE)
			if gone.size.x > 4:
				draw_rect(gone.grow(-2), BLACK)


## A picked play's details, above its card, clear of the ball, the window it would land in, and any kicks in the end zone.
func matrix(card: Dictionary, over: Rect2, spot: int, kicks := false) -> void:
	var right := yard_x(100) if kicks else safe.end.x - 4
	var wide := 352.0
	var tall := 200.0
	var area := Rect2(clampf(over.get_center().x - wide / 2, safe.position.x + 4, right - wide), maxf(over.position.y - 24 - tall, safe.position.y + (56 if phone else 64)), wide, tall)
	var from := yard_x(spot) - 36
	var to := yard_x(minf(spot + card.high + 0.5, 104)) + 12
	if area.position.x < to and area.end.x > from:
		var left := from - wide - 6
		var go_left := left >= safe.position.x and (area.position.x - left < to - area.position.x or to + wide > right)
		area.position.x = left if go_left else to
	panel(area, FACE, true)
	var middle := area.get_center().x + 3
	var name := "%s %s" % [card.perk, Rules.LEADS[card.family]]
	loud(name, middle, area.position.y + 18, fit(name, 25, wide - 24), Color.WHITE, 0, 0)
	perk_line(card.perk, card.perk_on, middle, area.position.y + 42, wide - 12, card.perk_chance)
	var play: Dictionary = Rules.PLAYS[card.family]
	var lines := ["BIG PLAY: %d TO %d MORE YARDS" % play.big_yards,
		"%s %d%%: LOSE %d TO %d YARDS" % ["LOSS" if Rules.is_run(card.family) else "SACK", card.loss, play.loss_yards[0], play.loss_yards[1]], "USES %d SECONDS" % card.seconds if card.seconds else "USES NO TIME"]
	for i in 3:
		Kit.text(self, Kit.BOLD, lines[i], middle, area.position.y + 62 + i * 18.5, 20, QUIET, 0, wide - 16)
	var cell := Vector2((wide - 24) / 2, 41)
	for scheme in 4:
		var rating := Rules.play_rating(card.family, scheme)
		var box := Rect2(area.position + Vector2(10 + (scheme % 2) * (cell.x + 4), 111 + (scheme / 2) * (cell.y + 3)), cell)
		poly(cut(box, 9), RATINGS[rating])
		Kit.shield(self, scheme, box.position + Vector2(22, 20), 33, BLUE, Color.WHITE)
		Kit.text(self, lean, rating, box.position.x + 43, box.position.y + 11, 20, Color.WHITE)
		Kit.text(self, Kit.MEDIUM, Rules.NAMES[scheme] + " D", box.position.x + 43, box.position.y + 30, 20, Color.WHITE, -1, cell.x - 44)


# -- coaches on the sideline ------------------------------------------------------------------


## What an item helps, as symbols: its plays, a shield round each for theirs, or a football or a plain shield for all of them.
func _helps(kind: String, name: String, middle: Vector2, tall: float, dim: float) -> void:
	var plays: String = Perks.rows(kind, name)[0][1]
	var families := [0, 1] if plays.ends_with("RUN") else [3] if plays == "DEEP PASS" else [2, 3] if plays.ends_with("PASS") else [-1]
	for i in families.size():
		var at := middle + Vector2((i - (families.size() - 1) / 2.0) * (tall + 10), 0)
		if Perks.for_defense(kind, name):
			Kit.shield(self, families[i], at, tall + 3, BLUE if families[i] >= 0 else Color.WHITE, Color.WHITE.darkened(dim))
		elif families[i] >= 0:
			Kit.symbol(self, families[i], at, tall, Color.WHITE.darkened(dim), FACE, Color.WHITE.darkened(dim))
		else:
			Kit.football(self, at, tall * 1.5, -0.3)


## A coach's look: helping now ("gain" is what they add, under their name), waiting (calm), or not helping with what is picked (dim).
func head_coach(r: Rect2, name: String, gain: String, dim: bool, hot := false) -> void:
	draw_rect(Rect2(r.position + Vector2(4, 5), r.size), BLACK)
	draw_rect(r, side_color(Perks.for_defense(Perks.HEAD, name)).darkened(0.3) if gain else Color("1c222b") if dim else Color("34404f"))
	var key := "coach " + name
	if not _heads.has(key):
		_heads[key] = load("res://art/coaches/%s.png" % COACHES.get(name, name.to_lower().replace(" ", "_")))
	var art: Texture2D = _heads[key]
	var wide := art.get_width() * (r.size.y - 26) / art.get_height()
	draw_texture_rect(art, Rect2(r.get_center().x - wide / 2, r.position.y + 5, wide, r.size.y - 26), false, Color(0.4, 0.42, 0.46) if dim else Color.WHITE)
	var strip := Rect2(r.position.x, r.end.y - 25, r.size.x, 25)
	draw_rect(strip, GOLD if gain else BLACK)
	if gain:
		var named := Rect2(r.position.x, r.end.y - 48, r.size.x, 23)
		draw_rect(named, BLACK)
		squeeze(Kit.BOLD, name, named.get_center().x, named.get_center().y + 1, 20, Color.WHITE, r.size.x - 8)
	squeeze(Kit.HEAVY if gain else Kit.BOLD, gain if gain else name, strip.get_center().x, strip.get_center().y, 20, BLACK if gain else Color("8d97a5") if dim else Color.WHITE, r.size.x - 8)
	draw_rect(r.grow(-2), GOLD if gain or hot else GRAY if dim else QUIET, false, 4 if gain or hot else 2)


## As in the shop, his picture at the left and his name on top. Under it, what he helps, or what he adds now.
func assistant(r: Rect2, name_: String, gain: String, dim: bool, hot := false) -> void:
	draw_rect(Rect2(r.position + Vector2(4, 5), r.size), BLACK)
	poly(cut(r, 7), GOLD if gain else WELL if dim else FACE)
	var photo := Rect2(r.position + Vector2(2, 2), Vector2(r.size.y - 4, r.size.y - 4))
	var side := flat(side_color(Perks.for_defense(Perks.ASSISTANT, name_)))
	draw_rect(photo, side.darkened(0.55) if dim and not gain else side)
	art(assistant_art(name_), photo.grow(-2), Color(0.45, 0.47, 0.5) if dim and not gain else Color.WHITE)
	var words := Rect2(photo.end.x + 4, r.position.y, r.end.x - photo.end.x - 7, r.size.y)
	tight(Kit.MEDIUM, name_, words.position.x, r.position.y + 11, 20, BLACK if gain else Color("8d97a5") if dim else Color.WHITE, words.size.x)
	if gain:
		draw_rect(Rect2(photo.end.x, r.end.y - 20, r.end.x - photo.end.x - 2, 18), BLACK)
		tight(Kit.BOLD, gain, words.position.x, r.end.y - 11, 20, GOLD, words.size.x)
	else:
		var plays: String = Perks.rows(Perks.ASSISTANT, name_)[0][1]
		var two := plays != "DEEP PASS" and (plays.ends_with("RUN") or plays.ends_with("PASS"))
		_helps(Perks.ASSISTANT, name_, Vector2(words.position.x + (21 if two else 10), r.end.y - 11), 15, 0.5 if dim else 0.0)
	poly(cut(r.grow(-1), 7), Color.TRANSPARENT, GOLD if gain or hot else GRAY if dim else QUIET, 4 if gain or hot else 2)


static func assistant_art(name: String) -> String:
	return "assistants/" + name.to_lower().replace(" ", "_").replace("-", "_")


## A coach's name and line, over the field above where they stand.
func coach_box(kind: String, name: String) -> void:
	var lines := break_lines(Kit.BOLD, Perks.line(kind, name), 22, 330)
	var tall := 100.0 + lines.size() * 24
	var area := Rect2(safe.end.x - 370, bottom_rect().position.y - 24 - tall, 356, tall)
	panel(area, FACE, true)
	var middle := area.get_center().x + 3
	loud(name, middle, area.position.y + 24, fit(name, 27, 330), Color.WHITE, 0, 0)
	Kit.text(self, Kit.BOLD, "HEAD COACH" if kind == Perks.HEAD else "ASSISTANT COACH", middle, area.position.y + 48, 20, QUIET, 0)
	var when := Perks.when(kind, name)
	var tag := Kit.width(Kit.BOLD, when, 20) + 16
	draw_rect(Rect2(middle - tag / 2, area.position.y + 63, tag, 22), GOLD)
	Kit.text(self, Kit.BOLD, when, middle, area.position.y + 74, 20, BLACK, 0)
	for i in lines.size():
		Kit.text(self, Kit.BOLD, lines[i], middle, area.position.y + 102 + i * 24, 22, Color.WHITE, 0, 340)


## The coin, "turn" half-turns into its spin; it shows "heads" at each whole even one.
func coin(center: Vector2, radius: float, turn: float, heads: bool) -> void:
	var thin := maxf(0.06, absf(cos(turn * PI)))
	var showing := heads == (posmod(roundi(turn), 2) == 0)
	for ring in [[1.08, BLACK], [1.0, Color("c98f00")], [0.88, GOLD]]:
		draw_set_transform(center, 0, Vector2(1, thin) * ring[0])
		draw_circle(Vector2.ZERO, radius, ring[1])
	draw_set_transform(center, 0, Vector2(1, thin))
	loud("H" if showing else "T", 0, 0, int(radius * 1.2), BLACK, 0, 0)
	draw_set_transform(Vector2.ZERO)


# -- panels under the field ------------------------------------------------------------------


func _star(face: String, area: Rect2, wide: float, tall: float) -> void:
	var photo := Rect2(area.position + Vector2(3, 3), Vector2(wide, area.size.y - 6))
	backing(photo, side_color(face.begins_with("linebacker")))
	head(face, photo.get_center().x - 4, photo.end.y - tall * 0.32, tall, photo.end.y, Rect2(area.position.x + 3, 0, wide + 3, 9999))


## What happened, with the player it was about. "what" is {face, family, title, band ("play", "scheme", or none), big, note, and
## maybe labels, perk, perk_on, and perk_chance}. Its buttons are drawn on top. "beside": a Challenge that can still be played stands at its right.
func result(what: Dictionary, beside := false) -> void:
	var area := result_rect(beside)
	panel(area)
	var photo := 229.0 if beside else 232.0
	_star(what.face, area, photo, photo * 0.68)
	var button_ := answer_rect(0, 1, beside)
	var middle := button_.get_center().x if beside else (area.position.x + photo + button_.position.x) / 2 + 2
	var room := button_.size.x if beside else button_.position.x - area.position.x - photo - 32
	# where each line stands: with a Challenge beside it, above the buttons
	var at: Dictionary = {title = 22, band = 60, big = 120, note = 141, perk = 141} if beside else {title = 42, band = 95, big = 172, note = 228, perk = 278}
	var perk: String = what.get("perk", "")
	var note: String = what.get("note", "")
	if beside and (note or perk):
		at.big = 106
	loud(what.title, middle, area.position.y + at.title, fit(what.title, 27, room), Color.WHITE, 0, 0)
	var banded: bool = what.get("band", "") != ""
	if banded:
		var on_defense: bool = what.band == "scheme"
		var color := side_color(on_defense)
		var band := Rect2(middle - room / 2, area.position.y + at.band - 20, room - 8, 40)
		poly(slant(band, 10), color)
		var name_: String = Rules.NAMES[what.family] + (" D" if on_defense else "")
		var tall := fit(name_, 27, room - 70)
		var left := middle - (Kit.width(lean, name_, tall) + 42) / 2
		if on_defense:
			Kit.shield(self, what.family, Vector2(left + 16, band.get_center().y), 36, color, Color.WHITE)
		else:
			Kit.symbol(self, what.family, Vector2(left + 16, band.get_center().y), 30, Color.WHITE, color.darkened(0.5))
		loud(name_, left + 42, band.get_center().y, tall)
	var up := 0 if banded else 26  # nothing above it
	loud(what.big, middle, area.position.y + at.big - up, fit(what.big, 50 if not beside else 44 if note else 48, room), GOLD, 0, 0)
	if note and not (beside and perk):
		tight(lean if what.get("loud_note", false) else Kit.BOLD, note, middle, area.position.y + at.note - up, 23, Color.WHITE, room, 0)
	var labels: Array = what.get("labels", [])
	for i in labels.size():
		chip(Rect2(middle - 120, area.position.y + 196 + i * 44, 240, 36), labels[i][0], side_color(i == 1), 23)
	if perk:
		perk_line(perk, what.perk_on, middle, area.position.y + at.perk, room + 20, what.get("perk_chance", -1))
	if beside:
		var words := "OR PLAY YOUR CHALLENGE"
		var long := Kit.width(Kit.BOLD, words, 22)
		Kit.text(self, Kit.BOLD, words, middle - long / 2 - 18, area.end.y - 27, 22, GOLD)
		right_arrow(Vector2(middle + long / 2 + 10, area.end.y - 27), 28)


## The rival's last plays, newest last: {when, family (-1 for a kick), name, yards, label, color}. Yards come once they are known. "leader" is your defender
## who faces them all: {stamina, power, full_power}, and "was" what he had before the latest play, so what it took is hollow.
func drive(face: String, scheme: int, plays: Array, leader: Dictionary, was: int) -> void:
	var area := bottom_rect()
	panel(area)
	var photo := 220.0
	_star(face, area, photo, photo * 0.66)
	_plate(Rect2(area.position.x + photo - 64, area.position.y + 7, 64, 48), Rules.DEFENDERS[scheme], str(leader.power), leader.power < leader.full_power)
	var left := area.position.x + photo + 20
	var right := area.end.x - 14
	Kit.shield(self, scheme, Vector2(left + 18, area.position.y + 36), 44, BLUE, Color.WHITE)
	Kit.text(self, Kit.BOLD, "YOUR SCHEME", left + 46, area.position.y + 21, 20, Color.WHITE)
	loud(Rules.NAMES[scheme] + " D", left + 46, area.position.y + 46, 26, GOLD, -1, 0)
	var bars := right - 222
	Kit.text(self, Kit.BOLD, "STAMINA", bars, area.position.y + 21, 20, QUIET)
	stamina_bars(bars + 2, right - 2, area.position.y + 46, was, leader.stamina)
	var shown := plays.slice(-3)
	var wide := right - left + 4
	for i in shown.size():
		var play: Dictionary = shown[i]
		var fresh := i == shown.size() - 1
		var row := Rect2(left - 4, area.position.y + 72 + i * 59, wide, 52)
		poly(cut(row, 10), TILE_GRAY if fresh else WELL, GOLD if fresh else WELL, 3)
		var y := row.get_center().y
		tight(Kit.BOLD, play.when, row.position.x + 12, y, 21, QUIET, 80)
		if play.family >= 0:
			Kit.symbol(self, play.family, Vector2(row.position.x + 112, y), 27, Color.WHITE, BLACK)
		else:
			Kit.football(self, Vector2(row.position.x + 112, y), 32, -0.3)
		loud(play.name, row.position.x + 132, y, 21, Color.WHITE, -1, 0)
		loud(play.yards, row.end.x - 182, y, 27, GOLD, 1, 0)
		if play.label:
			chip(Rect2(row.end.x - 172, y - 17, 158, 34), play.label, play.color, 21)
	Kit.text(self, Kit.BOLD, "THEIR PLAYS RUN ON THEIR OWN", left, skip_rect().get_center().y, 20, QUIET, -1, skip_rect().position.x - left - 8)
