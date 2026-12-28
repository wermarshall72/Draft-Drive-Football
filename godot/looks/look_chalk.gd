extends "res://looks/look.gd"
## Look 2, CHALKBOARD: four long play strips on one shared yard ruler, so every window can be measured against the first down.

const RUN := Color("d9534a")
const PASS := Color("4a8fd6")
const BOARD := Color("20352f")
const CHALK := Color("f1f0e4")
const QUIET := Color("b4c4b8")
const WINDOW := Color("ffe066")
const TIRED := Color("ff9a8d")
const FROM := -3.0  # the ruler's yards
const TO := 23.0
const LEFT := 404.0
const RIGHT := 384.0

var chalk: ColorRect


func _ready() -> void:
	chalk = ColorRect.new()
	chalk.set_anchors_preset(PRESET_FULL_RECT)
	chalk.mouse_filter = MOUSE_FILTER_IGNORE
	chalk.material = ShaderMaterial.new()
	chalk.material.shader = preload("res://looks/chalk.gdshader")
	add_child(chalk)


func _lanes() -> Rect2:
	var top := safe.position.y + (92 if phone else 122)
	return Rect2(safe.position.x, top, safe.size.x, safe.end.y - top - (90 if phone else 100))


func card_rect(index: int) -> Rect2:
	var all := _lanes()
	var gap := 8.0
	var tall := (all.size.y - 3 * gap) / 4
	return Rect2(all.position.x, all.position.y + index * (tall + gap), all.size.x, tall)


func ruler(yard: float) -> float:
	var all := _lanes()
	return lerpf(all.position.x + LEFT, all.end.x - RIGHT, (yard - FROM) / (TO - FROM))


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), BOARD)
	var all := _lanes()
	_top()
	# the ruler every strip is measured on
	for yard in [0, 5, 10, 15, 20]:
		draw_line(Vector2(ruler(yard), all.position.y - 6), Vector2(ruler(yard), all.end.y), Color(CHALK, 0.55 if yard == 0 else 0.16), 3 if yard == 0 else 2)
		Kit.text(self, Kit.MEDIUM, "BALL" if yard == 0 else "+%d" % yard, ruler(yard), all.position.y - 20, 20, QUIET, 0)
	for i in 3:
		Kit.text(self, Kit.MEDIUM, ["BIG PLAY", "TURNOVER", "INCOMPLETION"][i], _column(i), all.position.y - 20, 20, QUIET, 0)
	var first := ruler(now.to_go)
	draw_dashed_line(Vector2(first, all.position.y - 6), Vector2(first, all.end.y), CHALK, 5, 14)
	for i in 4:
		_strip(i)
	Kit.box(self, Rect2(first - 50, all.end.y - 2, 100, 26), CHALK, 4)
	Kit.text(self, Kit.HEAVY, "1ST DOWN", first, all.end.y + 11, 20, BOARD, 0, 100)
	_foot()


func _column(index: int) -> float:
	return _lanes().end.x - RIGHT + [66.0, 182.0, 314.0][index]


func _top() -> void:
	var top := safe.position.y
	var tall := 52.0 if phone else 66.0
	Kit.text(self, Kit.HEAVY, "%s & %d" % [Kit.ordinal(now.down), now.to_go], safe.position.x + 4, top + tall / 2, 46, CHALK)
	# the whole field, small
	var strip := Rect2(safe.position.x + 216, top + tall / 2 - 13, 380, 26)
	draw_rect(strip, CHALK, false, 2.5)
	for i in range(1, 10):
		var x := strip.position.x + strip.size.x * i / 10
		draw_line(Vector2(x, strip.position.y), Vector2(x, strip.end.y), Color(CHALK, 0.35), 2)
	Kit.football(self, Vector2(strip.position.x + strip.size.x * now.spot / 100.0, strip.get_center().y), 32)
	var right := safe.end.x - 4
	Kit.text(self, Kit.BOLD, "%s  %d" % [now.rival, now.score[1]], right, top + tall / 2, 28, CHALK, 1)
	Kit.text(self, Kit.BOLD, "%s  %d" % [now.you, now.score[0]], right - 190, top + tall / 2, 28, CHALK, 1)
	Kit.text(self, Kit.MEDIUM, now.half, strip.end.x + 34, top + tall / 2 - 12, 20, QUIET)
	Kit.text(self, Kit.MEDIUM, now.clock, strip.end.x + 34, top + tall / 2 + 13, 22, CHALK)


func _strip(index: int) -> void:
	var card: Dictionary = now.hand[index]
	var play: Dictionary = Rules.PLAYS[card.family]
	var up: float = lift[index]
	var area := card_rect(index)
	var color := RUN if Rules.is_run(card.family) else PASS
	var mid := area.get_center().y
	Kit.box(self, area, Color(CHALK, 0.05 + 0.09 * up), 8, 3, Color(CHALK, 0.22 + 0.78 * up))
	# its magnet
	var plate := Rect2(area.position + Vector2(6, 6), Vector2(LEFT - 30, area.size.y - 12))
	Kit.box(self, plate, color.darkened(0.22), 6)
	draw_rect(Rect2(plate.position, Vector2(58, plate.size.y)), color.darkened(0.42))
	Kit.symbol(self, card.family, Vector2(plate.position.x + 29, mid), 38, Color.WHITE, color.darkened(0.42))
	var x := plate.position.x + 70
	var upper := plate.position.y + plate.size.y * (0.29 if card.effect else 0.5)
	Kit.text(self, Kit.HEAVY, Rules.NAMES[card.family], x, upper, 26, Color.WHITE)
	if card.effect:
		var ink := Color.WHITE if card.effect_on else Color(1, 1, 1, 0.68)
		Kit.text(self, Kit.BOLD, card.effect, x, plate.position.y + plate.size.y * 0.56, 20, ink)
		Kit.text(self, Kit.MEDIUM, Rules.effect_line(card.family, card.effect), x, plate.position.y + plate.size.y * 0.82, 20, ink, -1, plate.end.x - x - 104)
	# the player who runs it
	var who := plate.end.x - 92
	Kit.text(self, Kit.MEDIUM, Rules.LEADS[card.family], who, plate.position.y + plate.size.y * 0.22, 20, Color.WHITE)
	var tired: bool = card.power < card.full_power
	if tired:
		Kit.box(self, Rect2(who - 6, plate.position.y + plate.size.y * 0.54 - 15, 48, 30), Color("14211f"), 4)
	Kit.text(self, Kit.HEAVY, str(card.power), who, plate.position.y + plate.size.y * 0.54, 28, TIRED if tired else Color.WHITE)
	for bar in 4:
		var full := clampf(card.half_bars / 2.0 - bar, 0, 1)
		var pip := Rect2(who + bar * 20, plate.position.y + plate.size.y * 0.8, 17, 10)
		draw_rect(pip, Color(0, 0, 0, 0.45))
		draw_rect(Rect2(pip.position, Vector2(17 * full, 10)), Color.WHITE)
	# range and window
	var line := mid + 16
	draw_line(Vector2(ruler(play.low - 0.5), line), Vector2(ruler(play.high + 0.5), line), Color(CHALK, 0.8), 4)
	for end in [play.low - 0.5, play.high + 0.5]:
		draw_line(Vector2(ruler(end), line - 9), Vector2(ruler(end), line + 9), Color(CHALK, 0.8), 4)
	var window := Rect2(ruler(card.low - 0.5), line - 13, ruler(card.high + 0.5) - ruler(card.low - 0.5), 26)
	Kit.box(self, window, WINDOW, 4)
	var words := "%d TO %d" % [card.low, card.high]
	var room := Kit.width(Kit.HEAVY, words, 34) + 16
	draw_rect(Rect2(window.get_center().x - room / 2, mid - 36, room, 36), BOARD.lerp(CHALK, 0.05 + 0.09 * up))
	Kit.text(self, Kit.HEAVY, words, window.get_center().x, mid - 18, 34, WINDOW, 0)
	var rows := chances(card)
	if rows.size() < 3:
		Kit.text(self, Kit.HEAVY, "-", _column(2), mid, 32, QUIET, 0)
	for i in rows.size():
		Kit.text(self, Kit.HEAVY, "%d%%" % rows[i][1], _column(i), mid, 32, CHALK, 0)


func _foot() -> void:
	var area := Rect2(safe.position.x, safe.end.y - (58 if phone else 66), safe.size.x, 58 if phone else 66)
	var mid := area.get_center().y
	Kit.box(self, Rect2(area.end.x - 150, area.position.y + 4, 150, area.size.y - 8), Color(0, 0, 0, 0), 8, 3, CHALK)
	Kit.text(self, Kit.BOLD, "PLAYBOOK", area.end.x - 75, mid, 22, CHALK, 0, 140)
	if picked < 0:
		Kit.text(self, Kit.MEDIUM, ("TAP" if phone else "POINT AT") + " A PLAY TO SEE WHICH SCHEMES STOP IT", area.position.x + 4, mid, 22, QUIET)
		return
	var card: Dictionary = now.hand[picked]
	var wide := 170.0
	for scheme in 4:
		var rating := Rules.play_rating(card.family, scheme)
		var spot := Rect2(area.position.x + scheme * (wide + 6), area.position.y, wide, area.size.y)
		Kit.box(self, spot, {GOOD = Color("2e8b57"), BAD = Color("a8362f"), OK = Color("48605a")}[rating], 6)
		Kit.shield(self, scheme, Vector2(spot.position.x + 24, mid), 36, RUN if Rules.is_run(scheme) else PASS, Color.WHITE)
		Kit.text(self, Kit.HEAVY, rating, spot.position.x + 46, mid - 12, 22, Color.WHITE)
		Kit.text(self, Kit.MEDIUM, Rules.NAMES[scheme] + " D", spot.position.x + 46, mid + 13, 20, Color.WHITE, -1, wide - 48)
	var lines := details(card)
	for i in 3:
		Kit.text(self, Kit.MEDIUM, "%s: %s" % lines[i], area.position.x + 4 * (wide + 6) + 14, mid + (i - 1) * 21, 20, CHALK, -1, area.end.x - area.position.x - 4 * (wide + 6) - 174)
