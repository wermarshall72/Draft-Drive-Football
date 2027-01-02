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
const CARD := Vector2(236, 326)
const PHOTO := 118.0  # how tall the picture on a card is
const TIRING := [Color("f0332c"), Color("ff8c1a"), Color("ffd60a"), Color("35e06a")]  # one bar of stamina left, two, three, and full
const GAP := 18.0
const COACH_GAP := 14.0  # between cards while coaches stand beside them
const TILE := 62.0  # an assistant coach's height
const ZONE := 116.0  # an end zone's width

## Each head coach's picture, where it has another name.
const COACHES := {"RUN HEAVY": "ground_and_pound", "PASS HEAVY": "air_raid", "MANY PLAYS": "option_spread", "SAME PLAY": "pro_style", "4TH DOWN": "fourth_down",
	"RUN WALL": "pressure_blitz", "PASS WALL": "coverage", "NEW DEFENSE": "balanced", "SAME DEFENSE": "run_stop", "TAKEAWAYS": "ball_hawk"}

static var lean: FontVariation  # the big letters, leaning forward
static var _heads := {}

var safe := Rect2()  # clear of a phone's notch and home bar
var phone := false
var held := 3  # how many cards a hand holds
var coached := false  # coaches stand on the sideline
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


## Among "count" cards, in the middle.
func card_rect(index: int, count := 4) -> Rect2:
	var gap := COACH_GAP if coached else GAP
	return Rect2(Vector2(safe.get_center().x - (count * (CARD.x + gap) - gap) / 2 + index * (CARD.x + gap), safe.end.y - CARD.y - 4), CARD)


## The room four cards take, as schemes always do. Coaches and buttons stand beside it, so they stay put for a hand of three.
func bottom_rect() -> Rect2:
	return Rect2(card_rect(0).position, card_rect(3).end - card_rect(0).position)


## Two head coaches left of the cards, above the buttons there; assistants right of them, from the top.
func head_rect(index: int, over_challenge: bool) -> Rect2:
	var area := bottom_rect()
	var left := playbook_rect().position.x
	var tall := ((challenge_rect() if over_challenge else playbook_rect()).position.y - area.position.y) / 2 - 7
	return Rect2(left, area.position.y + index * (tall + 7), area.position.x - 11 - left, tall)


func assistant_rect(index: int) -> Rect2:
	var area := bottom_rect()
	var left := area.end.x + 16
	return Rect2(left, area.position.y + index * (TILE + 4), safe.end.x + (12 if phone else -2) - left, TILE)


func challenge_rect() -> Rect2:
	var book := playbook_rect()
	return Rect2(book.position - Vector2(0, 54), Vector2(book.size.x, 44))


## With coaches beside the cards, the kicks move into the end zone they are aimed at (its name makes room), bottom first.
func kick_rect(tall: float, from_bottom: float) -> Rect2:
	if not coached:
		return side_rect(tall, from_bottom)
	var area := field_rect()
	return Rect2(area.end.x - ZONE + 6, area.end.y - 10 - from_bottom - tall, ZONE - 22, tall)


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


## The choices beside the hand, bottom first.
func side_rect(tall: float, from_bottom: float) -> Rect2:
	return Rect2(bottom_rect().end.x + (9 if phone else 8), safe.end.y - 8 - from_bottom - tall, 88.0 if phone else 100.0, tall)


func playbook_rect() -> Rect2:
	return Rect2(safe.position.x - (14 if phone else 0), safe.end.y - 58, 102 if phone else 112, 50)


## A panel's buttons: one large, or two.
func answer_rect(index: int, count: int) -> Rect2:
	var area := bottom_rect()
	if count == 1:
		return Rect2(area.end.x - 296, area.get_center().y - 75, 268, 150)
	return Rect2(area.end.x - 296, area.position.y + 26 + index * 142, 268, 126)


func skip_rect() -> Rect2:
	var area := bottom_rect()
	return Rect2(area.end.x - 218, area.end.y - 66, 196, 48)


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
		Kit.text(self, Kit.BOLD, small, middle.x, middle.y + 28, 24, ink, 0, r.size.x - 18)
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


## Asks one question about the rival, on the emptier side of the ball. "labels" are [words, is it about runs].
func question(words: String, about: String, labels: Array, ball_yard: float) -> void:
	var field := field_rect()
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
	var area := Rect2(0, field.get_center().y - 64, clampf(wide + 60, 520, room), 128)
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
	var from := Rect2(start, 0, minf(art.get_width(), (edge.end.x - left) / by) - start, kept)
	draw_texture_rect_region(art, Rect2(left + from.position.x * by, top, from.size.x * by, kept * by), from)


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


# -- cards (drawn from this layer's own corner, so the layer can move and tilt) --------------


## The player's picture, his position, and the card's name. A scheme has his power here too; a play has it under its window.
func _card_top(name: String, defense: bool, position_name: String, face: String, area: Rect2, power := "", tired := false) -> Rect2:
	var photo := Rect2(Vector2(3, 3), Vector2(area.size.x - 6, PHOTO))
	if face:
		backing(photo, side_color(defense))
		head(face, area.get_center().x - 6, photo.end.y - 36, 76, photo.end.y - 4, area.grow(5))
		_plate(Rect2(area.end.x - 66, photo.position.y + 4, 64, 48 if power else 27), position_name, power, tired)
	var out := 0.0 if area.size.x < CARD.x else 4.0  # past the card's sides
	var band := Rect2(-3 - out, photo.end.y - 34, area.size.x + 2 + 2 * out, 38)
	poly(slant(band, 10), BLACK)
	poly(slant(band.grow_individual(-4, -4, -4, -4), 9), side_color(defense))
	loud(name, area.get_center().x + 2, photo.end.y - 15, fit(name, 27, area.size.x - 22), Color.WHITE, 0, 9)
	return photo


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


## STAMINA and its four bars, for a play or a scheme. Picked, what one play will take is hollow, and a play says it here.
func stamina_row(left: int, uses: int, hot: bool, y: float, said := true) -> void:
	Kit.text(self, Kit.BOLD, "STAMINA", 11, y, 20, QUIET)
	var from := 17 + Kit.width(Kit.BOLD, "STAMINA", 20)
	var to := size.x - 10
	if hot and said:
		Kit.text(self, Kit.HEAVY, takes(uses), to + 2, y, 20, Color.WHITE, 1)
		to -= Kit.width(Kit.HEAVY, "-50%", 20) + 4
	stamina_bars(from, to, y, left, left - uses if hot else left)


## Four bars, filled to exactly what is left. What is between "kept" and "left" is hollow. Somebody with anything left always shows some.
func stamina_bars(from: float, to: float, y: float, left: int, kept: int) -> void:
	var pitch := (to - from + 5) / 4
	for bar in 4:
		var whole := Rect2(from + bar * pitch, y - 8, pitch - 5, 16)
		draw_rect(whole.grow(2), BLACK)
		draw_rect(whole, BAR)
		var ends := [kept, left].map(func(some): return maxf(clampf(float(some) / Rules.BAR - bar, 0, 1) * whole.size.x, 2.0 if bar == 0 and some > 0 else 0.0))
		draw_rect(Rect2(whole.position, Vector2(ends[0], 16)), stamina_color(left))
		if ends[1] > ends[0]:
			var gone := Rect2(whole.position + Vector2(ends[0], 0), Vector2(ends[1] - ends[0], 16))
			draw_rect(gone, Color.WHITE)
			if gone.size.x > 4:
				draw_rect(gone.grow(-2), BLACK)


## One play, as wide as this layer. "look" can hold: hot, low and high (the window as it slides), landed (yards: where the ball came down in it).
func play_card(card: Dictionary, look := {}) -> void:
	var area := Rect2(Vector2.ZERO, size)
	var play: Dictionary = Rules.PLAYS[card.family]
	var middle := area.get_center().x
	panel(area, FACE, look.get("hot", false))
	var photo := _card_top(Rules.NAMES[card.family], false, Rules.LEADS[card.family], face_name(card.perk, false), area)
	Kit.symbol(self, card.family, Vector2(26, photo.position.y + 27), 34, BLACK, BLACK, BLACK)
	Kit.symbol(self, card.family, Vector2(24, photo.position.y + 25), 31, Color.WHITE, RED.darkened(0.5))
	if card.get("upgraded", 0):
		draw_rect(Rect2(44, photo.position.y + 5, 34, 20), BLACK)
		Kit.text(self, Kit.HEAVY, "%+d" % card.upgraded, 61, photo.position.y + 15, 21, GOLD, 0)
	for good in 2:
		var scheme: int = Rules.OPPOSITES[card.family] if good == 1 else card.family
		var tile := Rect2(8 if good == 1 else area.end.x - 41, photo.end.y - 76, 34, 37)
		poly(cut(tile.grow(2), 8), BLACK)
		poly(cut(tile, 7), Color("1fae54") if good == 1 else Color("e02a26"), Color.WHITE, 2)
		Kit.shield(self, scheme, tile.get_center(), 30, BLUE, Color.WHITE)
	var y := photo.end.y + 4
	var words := "%d TO %d" % [card.low, card.high]
	var tall := fit(words, 41, area.size.x - 78)
	var span := Kit.width(lean, words, tall) + 9 + Kit.width(Kit.BOLD, "YARDS", 20)
	loud(words, middle - span / 2, y + 22, tall, GOLD, -1, 9)
	Kit.text(self, Kit.BOLD, "YARDS", middle + span / 2, y + 15 + tall * 0.35, 20, QUIET, 1)
	var bar := Rect2(42, y + 46, area.size.x - 84, 15)
	draw_rect(bar.grow(3), BLACK)
	draw_rect(bar, BAR)
	var step: float = bar.size.x / (card.range_high - play.low + 1)
	var low: float = look.get("low", card.low)
	var window := Rect2(bar.position.x + (low - play.low) * step, bar.position.y - 5, (look.get("high", card.high) - low + 1) * step, 25)
	draw_rect(window.grow(3), BLACK)
	draw_rect(window, GOLD)
	Kit.text(self, Kit.BOLD, str(play.low), bar.position.x - 9, bar.get_center().y, 21, QUIET, 1)
	Kit.text(self, Kit.BOLD, str(card.range_high), bar.end.x + 9, bar.get_center().y, 21, QUIET)
	if look.has("landed"):
		Kit.football(self, Vector2(bar.position.x + (look.landed - play.low + 0.5) * step, bar.get_center().y), 40, -0.3)
	var facts := [["POWER", str(card.power), TIRED if card.power < card.full_power else Color.WHITE], ["BIG PLAY", "%d%%" % card.big_play, BARS]]
	var wide := facts.map(func(one): return Kit.width(Kit.BOLD, one[0], 20) + Kit.width(Kit.HEAVY, one[1], 24) + 13)
	var spare: float = (area.size.x - 17 - wide[0] - wide[1]) / 2
	var at := 6.0
	for i in 2:
		var tile := Rect2(at, y + 68, wide[i] + spare, 28)
		poly(cut(tile, 6), BLACK)
		Kit.text(self, Kit.BOLD, facts[i][0], tile.position.x + 5, tile.get_center().y, 20, QUIET)
		Kit.text(self, Kit.HEAVY, facts[i][1], tile.end.x - 5, tile.get_center().y, 24 if spare >= 0 else 21, facts[i][2], 1)
		at = tile.end.x + 5
	stamina_row(card.stamina, card.uses, look.get("hot", false), y + 110)
	var rows := [["TURNOVER", card.turnover]] + ([["INCOMPLETION", card.miss]] if card.miss else [])
	for i in rows.size():
		Kit.text(self, Kit.BOLD, rows[i][0], 11, y + 130 + i * 17.5, 20, QUIET)
		Kit.text(self, Kit.HEAVY, "%d%%" % rows[i][1], area.end.x - 12, y + 130 + i * 17.5, 21, Color.WHITE, 1)
	if card.effect:
		var foot := Rect2(3, area.end.y - 45, area.size.x - 6, 42)
		draw_colored_polygon(PackedVector2Array([foot.position + Vector2(1, 0), Vector2(foot.end.x + 2, foot.position.y), foot.end, Vector2(foot.position.x, foot.end.y)]), GOLD if card.effect_on else GRAY)
		var ink := BLACK if card.effect_on else Color.WHITE
		Kit.text(self, lean, card.effect, middle, foot.position.y + 12, 20, ink, 0)
		squeeze(Kit.BOLD, Perks.line(Perks.CARD, card.effect, card.family), middle, foot.position.y + 31, 20, ink, foot.size.x - 8)


## One scheme: what it stops, what beats it, and how tired the defender is who would lead it. Picked, its matrix takes the picture's place.
func scheme_card(scheme: Dictionary, hot := false) -> void:
	var area := Rect2(Vector2.ZERO, CARD)
	var family: int = scheme.family
	var middle := area.get_center().x
	panel(area, FACE, hot)
	if hot:
		for play in 4:
			var rating: String = {"GOOD": "BAD", "BAD": "GOOD", "OK": "OK"}[Rules.play_rating(play, family)]
			var spot := Rect2(Vector2(11 + (play % 2) * 113, 5 + (play / 2) * 41), Vector2(110, 39))
			poly(cut(spot, 8), RATINGS[rating])
			Kit.symbol(self, play, spot.position + Vector2(19, 12), 20, Color.WHITE, BLACK)
			Kit.text(self, lean, rating, spot.position.x + 38, spot.position.y + 12, 20, Color.WHITE)
			Kit.text(self, Kit.MEDIUM, Rules.NAMES[play], spot.get_center().x, spot.position.y + 29, 20, Color.WHITE, 0, 110)
	var photo := _card_top(Rules.NAMES[family] + " D", true, Rules.DEFENDERS[family], "" if hot else face_name(scheme.perk, true), area, str(scheme.power), scheme.power < scheme.full_power)
	if not hot:
		Kit.shield(self, family, Vector2(32, photo.position.y + 31), 46, BLUE, Color.WHITE)
	var y := photo.end.y + 4
	var more: int = scheme.stops - Rules.SCHEME_STOP - scheme.perk_stops  # his perk's own line says what it adds
	var stronger := Perks.stops_more(more) if more > 0 else ""
	var tight := 1 if hot and stronger else 0  # two lines under the bars need the room
	for good in 2:
		var row := Rect2(8, y + 5 - tight + good * (34 - 6 * tight), area.size.x - 16, 30 - 4 * tight)
		poly(cut(row, 7), GOOD if good == 0 else BAD)
		Kit.text(self, Kit.BOLD, ["STOPS", "BEATEN BY"][good], row.position.x + 9, row.get_center().y, 20, Color.WHITE)
		Kit.text(self, Kit.HEAVY, Rules.NAMES[family if good == 0 else Rules.OPPOSITES[family]], row.end.x - 7, row.get_center().y, 20, Color.WHITE, 1, 110)
	stamina_row(scheme.stamina, scheme.uses, hot, y + 84 - 13 * tight, false)
	if hot:
		Kit.text(self, Kit.BOLD, takes(scheme.uses) + " A PLAY", middle, y + 105 - 16 * tight, 21, Color.WHITE, 0)
	if stronger:
		Kit.text(self, Kit.BOLD, stronger, middle, y + 105 + tight, 21, GOLD, 0)
	var top := area.end.y - 82
	draw_rect(Rect2(11, top, area.size.x - 18, 2), GRAY)
	var when := Perks.when(Perks.PERK, scheme.perk)
	var lines := break_lines(Kit.BOLD, Perks.line(Perks.PERK, scheme.perk, 0, scheme.perk_chance), 20, area.size.x - 10)
	var up := 0 if lines.size() == 1 else 6  # two lines need the room
	Kit.text(self, lean, scheme.perk, middle, top + 17 - up / 2.0, fit(scheme.perk, 22, 214), Color.WHITE, 0)
	var tag := Kit.width(Kit.BOLD, when, 20) + 14
	draw_rect(Rect2(middle - tag / 2, top + 30 - up, tag, 21 - up / 3.0), GOLD if scheme.perk_on else GRAY)
	Kit.text(self, Kit.BOLD, when, middle, top + 40 - up, 20, BLACK if scheme.perk_on else Color.WHITE, 0)
	for i in lines.size():
		Kit.text(self, Kit.BOLD, lines[i], middle, top + 64 - 2 * up + i * 18, 20, Color.WHITE, 0, area.size.x - 8)


## A picked play's details, above its card, clear of the ball, the window it would land in, and any kicks in the end zone.
func matrix(card: Dictionary, index: int, spot: int, kicks := false) -> void:
	var over := card_rect(index, held)
	var right := yard_x(100) if kicks and coached else safe.end.x - 4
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


## The name, and what it helps or what it adds. His picture is too small to read here (tried in step 4B).
func assistant(r: Rect2, name: String, gain: String, dim: bool, hot := false) -> void:
	draw_rect(Rect2(r.position + Vector2(4, 5), r.size), BLACK)
	draw_rect(r, GOLD if gain else WELL if dim else FACE)
	var room := r.size.x - 9
	var gains := break_lines(Kit.BOLD, gain, 20, room * 1.33) if gain else []
	var lines := [name] if gains.size() > 1 else break_lines(Kit.MEDIUM, name, 20, room * 1.33 if name.count(" ") > 1 else room * 0.9)
	var ink := BLACK if gain else Color("8d97a5") if dim else Color.WHITE
	var last := 22.0 * maxi(1, gains.size())
	for i in lines.size():
		squeeze(Kit.MEDIUM, lines[i], r.get_center().x, r.position.y + 1 + (r.size.y - last) * (i + 0.5) / lines.size(), 20, ink, room)
	if gain:
		draw_rect(Rect2(r.position.x, r.end.y - last, r.size.x, last), BLACK)
		for i in gains.size():
			squeeze(Kit.BOLD, gains[i], r.get_center().x, r.end.y - last + 11 + i * 20, 20, GOLD, room)
	else:
		_helps(Perks.ASSISTANT, name, Vector2(r.get_center().x, r.end.y - 14), 18, 0.5 if dim else 0.0)
	draw_rect(r.grow(-2), GOLD if gain or hot else GRAY if dim else QUIET, false, 4 if gain or hot else 2)


static func assistant_art(name: String) -> String:
	return "assistants/" + name.to_lower().replace(" ", "_").replace("-", "_")


## A coach's name and line, over the field above where they stand.
func coach_box(kind: String, name: String) -> void:
	var lines := break_lines(Kit.BOLD, Perks.line(kind, name), 22, 330)
	var tall := 100.0 + lines.size() * 24
	var area := Rect2(safe.position.x + 6 if kind == Perks.HEAD else safe.end.x - 370, bottom_rect().position.y - 24 - tall, 356, tall)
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
## maybe perk, perk_on, and perk_chance}. Its buttons are drawn on top.
func result(what: Dictionary) -> void:
	var area := bottom_rect()
	panel(area)
	_star(what.face, area, 340, 196)
	var middle := area.position.x + 520
	loud(what.title, middle, area.position.y + 42, fit(what.title, 30, 330), Color.WHITE, 0, 0)
	if what.get("band", ""):
		var on_defense: bool = what.band == "scheme"
		var color := side_color(on_defense)
		var band := Rect2(middle - 155, area.position.y + 72, 310, 46)
		poly(slant(band, 10), color)
		var name: String = Rules.NAMES[what.family] + (" D" if on_defense else "")
		var tall := fit(name, 29, 235)
		var left := middle - (Kit.width(lean, name, tall) + 46) / 2
		if on_defense:
			Kit.shield(self, what.family, Vector2(left + 18, band.get_center().y), 38, color, Color.WHITE)
		else:
			Kit.symbol(self, what.family, Vector2(left + 18, band.get_center().y), 34, Color.WHITE, color.darkened(0.5))
		loud(name, left + 46, band.get_center().y, tall)
	var up := 0 if what.get("band", "") else 26  # nothing above it
	loud(what.big, middle, area.position.y + 172 - up, fit(what.big, 56, 330), GOLD, 0, 0)
	var note: String = what.get("note", "")
	Kit.text(self, lean if what.get("loud_note", false) else Kit.BOLD, note, middle, area.position.y + 228 - up, 24, Color.WHITE, 0, 336)
	var labels: Array = what.get("labels", [])
	for i in labels.size():
		chip(Rect2(middle - 120, area.position.y + 196 + i * 44, 240, 36), labels[i][0], side_color(i == 1), 23)
	if what.get("perk", ""):
		perk_line(what.perk, what.perk_on, middle, area.position.y + 278, 336, what.get("perk_chance", -1))


## The rival's last plays, newest last: {when, family (-1 for a kick), name, yards, label, color}. Yards come once they are known. "leader" is your defender
## who faces them all: {stamina, power, full_power}, and "was" what he had before the latest play, so what it took is hollow.
func drive(face: String, scheme: int, plays: Array, leader: Dictionary, was: int) -> void:
	var area := bottom_rect()
	panel(area)
	_star(face, area, 250, 150)
	_plate(Rect2(area.position.x + 184, area.position.y + 7, 64, 48), Rules.DEFENDERS[scheme], str(leader.power), leader.power < leader.full_power)
	var left := area.position.x + 276
	loud("YOUR SCHEME:", left, area.position.y + 34, 26, Color.WHITE, -1, 0)
	var after := left + Kit.width(lean, "YOUR SCHEME:", 26) + 34
	Kit.shield(self, scheme, Vector2(after, area.position.y + 34), 38, BLUE, Color.WHITE)
	loud(Rules.NAMES[scheme] + " D", after + 28, area.position.y + 34, 26, GOLD, -1, 0)
	var word := area.end.x - 244
	Kit.text(self, Kit.BOLD, "STAMINA", word, area.position.y + 34, 22, QUIET)
	stamina_bars(word + Kit.width(Kit.BOLD, "STAMINA", 22) + 8, area.end.x - 16, area.position.y + 34, was, leader.stamina)
	var shown := plays.slice(-3)
	for i in shown.size():
		var play: Dictionary = shown[i]
		var fresh := i == shown.size() - 1
		var row := Rect2(left - 4, area.position.y + 66 + i * 60, area.end.x - left - 14, 52)
		poly(cut(row, 10), TILE_GRAY if fresh else WELL, GOLD if fresh else WELL, 3)
		var y := row.get_center().y
		Kit.text(self, Kit.BOLD, play.when, row.position.x + 14, y, 22, QUIET, -1, 106)
		if play.family >= 0:
			Kit.symbol(self, play.family, Vector2(row.position.x + 138, y), 30, Color.WHITE, BLACK)
		else:
			Kit.football(self, Vector2(row.position.x + 138, y), 34, -0.3)
		loud(play.name, row.position.x + 162, y, 23, Color.WHITE, -1, 0)
		loud(play.yards, row.position.x + 430, y, 30, GOLD, 1, 0)
		if play.label:
			chip(Rect2(row.end.x - 238, y - 17, 222, 34), play.label, play.color)
	Kit.text(self, Kit.BOLD, "THEIR PLAYS RUN ON THEIR OWN", left, skip_rect().get_center().y, 22, QUIET)
