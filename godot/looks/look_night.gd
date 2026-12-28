extends "res://looks/look.gd"
## Look 1, NIGHT GAME: a hand of tall cards held up in front of the field, under the lights.
## A picked card paints its window on the grass ahead of the ball.

const RUN := Color("e5484d")
const PASS := Color("2f7de1")
const FACE := Color("171c2e")
const WINDOW := Color("c6f24e")
const FIRST := Color("ffc53d")
const QUIET := Color("a9b4cf")
const TIRED := Color("ff7b72")
const CARD := Vector2(236, 316)
const TAB := 56.0

var field: ColorRect
var paint: Control
var camera := 0.0


func _ready() -> void:
	field = ColorRect.new()
	field.show_behind_parent = true
	field.set_anchors_preset(PRESET_FULL_RECT)
	field.mouse_filter = MOUSE_FILTER_IGNORE
	field.material = ShaderMaterial.new()
	field.material.shader = preload("res://looks/night_field.gdshader")
	add_child(field)
	camera = now.spot + 7.0
	field.material.set_shader_parameter("camera", camera)
	field.material.set_shader_parameter("aspect", size.x / size.y)
	field.material.set_shader_parameter("far_y", _far())
	field.material.set_shader_parameter("near_y", _near())
	field.material.set_shader_parameter("numbers", now.numbers)


func _far() -> float:
	return (safe.position.y + (72 if phone else 98)) / size.y


func _near() -> float:
	return (_hand_top() + (20 if phone else 56)) / size.y


func _hand_top() -> float:
	return safe.end.y - CARD.y - TAB


## Where a spot on the field is on the screen, the same way the shader sees it.
func turf(yard: float, across: float) -> Vector2:
	var near := 1.0 / (_near() + 0.35)
	var depth := near + across / 53.3 * (1.0 / (_far() + 0.35) - near)
	return Vector2(0.5 + (yard - camera) / (size.x / size.y * depth * 22.8), 1.0 / depth - 0.35) * size


func strip(from: float, to: float, color: Color) -> void:
	draw_colored_polygon(PackedVector2Array([turf(from, 0), turf(from, 53.3), turf(to, 53.3), turf(to, 0)]), color)


func card_rect(index: int) -> Rect2:
	var gap := 14.0
	var left := safe.get_center().x - (4 * CARD.x + 3 * gap) / 2
	return Rect2(Vector2(left + index * (CARD.x + gap), safe.end.y - CARD.y), CARD)


func _draw() -> void:
	strip(now.spot - 0.15, now.spot + 0.15, Color("7db7ff"))
	strip(now.spot + now.to_go - 0.18, now.spot + now.to_go + 0.18, FIRST)
	for i in 4:
		if lift[i] > 0:
			var card: Dictionary = now.hand[i]
			strip(now.spot + card.low - 0.5, now.spot + card.high + 0.5, Color(WINDOW, 0.5 * lift[i]))
			for yard in [card.low - 0.5, card.high + 0.5]:
				strip(now.spot + yard - 0.12, now.spot + yard + 0.12, Color(WINDOW, lift[i]))
	Kit.football(self, turf(now.spot, 27), 40, -0.35)
	_score()
	for i in 4:
		if i != picked:
			_card(i)
	if picked >= 0:
		_card(picked)
		_details(now.hand[picked], lift[picked])
	_button(Rect2(safe.position.x, safe.position.y + 3, 140, 50), "PLAYBOOK")


func _score() -> void:
	var mid := safe.get_center().x
	var top := safe.position.y
	Kit.box(self, Rect2(mid - 372, top, 744, 56), Color("0c1020"), 10)
	Kit.box(self, Rect2(mid - 372, top, 232, 56), Color("26389a"), 10)
	Kit.box(self, Rect2(mid + 140, top, 232, 56), Color("a83238"), 10)
	Kit.text(self, Kit.BOLD, now.you, mid - 354, top + 28, 26, Color.WHITE)
	Kit.text(self, Kit.HEAVY, str(now.score[0]), mid - 158, top + 28, 38, Color.WHITE, 1)
	Kit.text(self, Kit.HEAVY, str(now.score[1]), mid + 158, top + 28, 38, Color.WHITE)
	Kit.text(self, Kit.BOLD, now.rival, mid + 354, top + 28, 26, Color.WHITE, 1)
	Kit.text(self, Kit.HEAVY, "%s & %d" % [Kit.ordinal(now.down), now.to_go], mid, top + 19, 28, FIRST, 0)
	Kit.text(self, Kit.MEDIUM, "%s  %s" % [now.half, now.clock], mid, top + 43, 20, QUIET, 0)


func _button(rect: Rect2, words: String) -> void:
	Kit.box(self, rect, Color("2b3350"), 10)
	Kit.text(self, Kit.BOLD, words, rect.get_center().x, rect.get_center().y, 22, Color.WHITE, 0, rect.size.x - 12)


func _card(index: int) -> void:
	var card: Dictionary = now.hand[index]
	var play: Dictionary = Rules.PLAYS[card.family]
	var color := RUN if Rules.is_run(card.family) else PASS
	var up: float = lift[index]
	var spot := card_rect(index)
	var tilt := deg_to_rad((index - 1.5) * 1.1) * (1.0 - up)
	var zoom := 1.0 + 0.035 * up
	draw_set_transform(spot.get_center() + Vector2(0, absf(index - 1.5) * 3 - 14 * up), tilt, Vector2.ONE * zoom)
	var at := -CARD / 2
	if card.effect:
		var lit: bool = card.effect_on
		Kit.box(self, Rect2(at + Vector2(10, -TAB + 2), Vector2(CARD.x - 20, TAB + 20)), Color("f4f1e6") if lit else Color("5d6680"), 10)
		Kit.text(self, Kit.HEAVY, card.effect, 0, at.y - TAB + 17, 21, Color("161a2b") if lit else Color.WHITE, 0, CARD.x - 28)
		Kit.text(self, Kit.MEDIUM, Rules.effect_line(card.family, card.effect), 0, at.y - 17, 20, Color("161a2b") if lit else Color.WHITE, 0, CARD.x - 24)
	Kit.box(self, Rect2(at + Vector2(0, 6 + 10 * up), CARD), Color(0, 0, 0, 0.45), 14)
	Kit.box(self, Rect2(at - Vector2(4, 4), CARD + Vector2(8, 8)), Color.WHITE if index == picked else Color("0a0d18"), 16)
	Kit.box(self, Rect2(at, CARD), FACE, 13)
	Kit.box(self, Rect2(at, Vector2(CARD.x, 142)), color, 13)
	draw_rect(Rect2(at + Vector2(0, 48), Vector2(CARD.x, 94)), color.darkened(0.42))
	draw_colored_polygon(PackedVector2Array([at + Vector2(96, 142), at + Vector2(140, 48), at + Vector2(CARD.x, 48), at + Vector2(CARD.x, 142)]), color.darkened(0.25))
	Kit.symbol(self, card.family, at + Vector2(27, 25), 29, Color.WHITE, color)
	Kit.text(self, Kit.HEAVY, Rules.NAMES[card.family], at.x + 50, at.y + 25, 25, Color.WHITE, -1, CARD.x - 56)
	Kit.player(self, card.family, at + Vector2(172, 141), 108)
	var tired: bool = card.power < card.full_power
	Kit.text(self, Kit.BOLD, Rules.LEADS[card.family], at.x + 14, at.y + 68, 20, Color.WHITE)
	Kit.text(self, Kit.HEAVY, str(card.power), at.x + 14, at.y + 95, 32, TIRED if tired else Color.WHITE)
	for bar in 4:
		var full := clampf(card.half_bars / 2.0 - bar, 0, 1)
		var pip := Rect2(at + Vector2(14 + bar * 21, 120), Vector2(18, 10))
		draw_rect(pip, Color(0, 0, 0, 0.45))
		draw_rect(Rect2(pip.position, Vector2(18 * full, 10)), Color.WHITE)
	# the window
	var yards := "%d TO %d" % [card.low, card.high]
	Kit.text(self, Kit.HEAVY, yards, 0, at.y + 173, 46, WINDOW, 0, CARD.x - 20)
	var bar_at := Rect2(at + Vector2(44, 205), Vector2(CARD.x - 88, 14))
	Kit.text(self, Kit.BOLD, str(play.low), bar_at.position.x - 8, bar_at.get_center().y, 20, QUIET, 1)
	Kit.text(self, Kit.BOLD, str(play.high), bar_at.end.x + 8, bar_at.get_center().y, 20, QUIET)
	Kit.box(self, bar_at, Color("3a435f"), 4)
	var step: float = bar_at.size.x / (play.high - play.low + 1)
	Kit.box(self, Rect2(bar_at.position + Vector2((card.low - play.low) * step, -4), Vector2((card.high - card.low + 1) * step, 22)), WINDOW, 4)
	var rows := chances(card)
	for i in rows.size():
		var y := at.y + 246 + i * 26
		Kit.text(self, Kit.MEDIUM, rows[i][0], at.x + 14, y, 20, QUIET)
		Kit.text(self, Kit.BOLD, "%d%%" % rows[i][1], at.x + CARD.x - 14, y, 22, Color.WHITE, 1)
	draw_set_transform(Vector2.ZERO)


func _details(card: Dictionary, shown: float) -> void:
	var wide := 356.0
	var tall := 130.0 if phone else 226.0
	var area := Rect2(safe.position.x, safe.position.y + (64 if phone else 76), wide, tall)
	var see := Color(1, 1, 1, shown)
	Kit.box(self, area, Color(FACE, 0.96 * shown), 12)
	var cell := Vector2((wide - 22) / 2, 54 if phone else 66)
	for scheme in 4:
		var rating := Rules.play_rating(card.family, scheme)
		var spot := Rect2(area.position + Vector2(8 + (scheme % 2) * (cell.x + 6), 8 + (scheme / 2) * (cell.y + 6)), cell)
		Kit.box(self, spot, Color({GOOD = Color("1f8a4c"), BAD = Color("b3282d"), OK = Color("454e6b")}[rating], shown), 7)
		Kit.shield(self, scheme, spot.position + Vector2(22, cell.y / 2), 34, RUN if Rules.is_run(scheme) else PASS, see)
		Kit.text(self, Kit.HEAVY, rating, spot.position.x + 44, spot.get_center().y - 11, 22, see)
		Kit.text(self, Kit.MEDIUM, Rules.NAMES[scheme] + " D", spot.position.x + 44, spot.get_center().y + 12, 20, see, -1, cell.x - 44)
	var lines := details(card)
	if phone:  # a second small box, across the field from the first, clear of the longest window
		var play: Dictionary = Rules.PLAYS[card.family]
		var other := Rect2(safe.end.x - 252, area.position.y, 252, 96)
		Kit.box(self, other, Color(FACE, 0.96 * shown), 12)
		for i in 3:
			var y := other.position.y + 20 + i * 28
			Kit.text(self, Kit.MEDIUM, lines[i][0], other.position.x + 12, y, 20, Color(QUIET, shown))
			var words: String = ["+%d TO %d" % play.big_yards, "-%d TO -%d" % play.loss_yards, "%d SECONDS" % card.seconds][i]
			Kit.text(self, Kit.MEDIUM, words, other.end.x - 12, y, 20, see, 1, 140)
		return
	var top := area.position.y + 2 * cell.y + 20
	var room := area.end.y - 6 - top
	for i in 3:
		var y := top + room * (i + 0.5) / 3
		Kit.text(self, Kit.MEDIUM, lines[i][0], area.position.x + 10, y, 20, Color(QUIET, shown))
		Kit.text(self, Kit.MEDIUM, lines[i][1], area.end.x - 10, y, 20, see, 1, wide - 126)
