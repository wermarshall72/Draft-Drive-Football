extends "res://looks/look.gd"
## The player's own layout (scores on top, flat field, four cards, the matrix above a picked card) with the poster's polish.
## The switches are the choices being asked about.

const RUN := Color("d8412f")
const PASS := Color("2867b8")
const INK := Color("1c2246")
const GRASS := Color("3f8f4c")
const LIGHT := {back = Color("e9d6a8"), ray = Color("f1e0b4"), face = Color("f7ecd0"), words = Color("1c2246"), quiet = Color("565a78"),
	window = Color("f4b41a"), number = Color("1c2246"), track = Color("dcc894"), edge = Color("1c2246"), tag = Color("1c2246")}
const DARK := {back = Color("1b2140"), ray = Color("212850"), face = Color("262e52"), words = Color("ffffff"), quiet = Color("b6bfdd"),
	window = Color("ffc933"), number = Color("ffc933"), track = Color("3d4774"), edge = Color("0b0e1f"), tag = Color("0b0e1f")}
const CARD := Vector2(236, 326)

var dark := false
var close := false
var shields := true


func _colors() -> Dictionary:
	return DARK if dark else LIGHT


func card_rect(index: int) -> Rect2:
	var gap := 18.0
	return Rect2(Vector2(safe.get_center().x - 2 * CARD.x - 1.5 * gap + index * (CARD.x + gap), safe.end.y - CARD.y - 4), CARD)


func _field() -> Rect2:
	var top := safe.position.y + (60 if phone else 74)
	return Rect2(safe.position.x, top, safe.size.x - 4, card_rect(0).position.y - top - 16)


func _draw() -> void:
	var c := _colors()
	draw_rect(Rect2(Vector2.ZERO, size), c.back)
	var sun := Vector2(size.x / 2, size.y * 0.55)
	for i in 24:
		var a := TAU * (i + 0.3) / 24
		draw_colored_polygon(PackedVector2Array([sun, sun + Vector2.from_angle(a) * size.x, sun + Vector2.from_angle(a + TAU / 48) * size.x]), c.ray)
	_score(c)
	_grass(c)
	var button := Rect2(safe.position.x, safe.end.y - 56, 104 if phone else 116, 50)
	if phone:
		button.position.x -= 14
	Kit.box(self, Rect2(button.position + Vector2(4, 4), button.size), c.edge, 6)
	Kit.box(self, button, PASS, 6, 3, c.edge)
	Kit.text(self, Kit.BOLD, "PLAYBOOK", button.get_center().x, button.get_center().y, 20, Color.WHITE, 0, button.size.x - 8)
	for i in 4:
		if i != picked:
			_card(i, c)
	if picked >= 0:
		_card(picked, c)
		_matrix(now.hand[picked], c)


func _score(c: Dictionary) -> void:
	var tall := 48.0 if phone else 60.0
	var wide := 380.0
	for side in 2:
		var area := Rect2(safe.position.x if side == 0 else safe.end.x - wide - 4, safe.position.y, wide, tall)
		Kit.box(self, Rect2(area.position + Vector2(4, 4), area.size), c.edge, 6)
		Kit.box(self, area, Color("26389a") if side == 0 else Color("b93a2c"), 6, 3, c.edge)
		var mid := area.get_center().y
		Kit.text(self, Kit.HEAVY, [now.you, now.rival][side], area.position.x + 18 if side == 0 else area.end.x - 18, mid, 30, Color.WHITE, -1 if side == 0 else 1)
		Kit.text(self, Kit.HEAVY, str(now.score[side]), area.end.x - 18 if side == 0 else area.position.x + 18, mid, 44, Color.WHITE, 1 if side == 0 else -1)
		if side == 0:
			Kit.football(self, Vector2(area.position.x + 42 + Kit.width(Kit.HEAVY, now.you, 30), mid), 34)
	var middle := safe.get_center().x
	Kit.text(self, Kit.HEAVY, "%s & %d" % [Kit.ordinal(now.down), now.to_go], middle, safe.position.y + tall * 0.33, 40 if not phone else 34, c.words, 0)
	Kit.text(self, Kit.BOLD, "%s  %s" % [now.half, now.clock], middle, safe.position.y + tall * 0.86, 21, c.quiet, 0)


func _yard_x(yard: float) -> float:
	var area := _field()
	return area.position.x + ((yard - now.spot + 12.0) * area.size.x / 50.0 if close else 116.0 + yard * (area.size.x - 232.0) / 100.0)


func _grass(c: Dictionary) -> void:
	var area := _field()
	Kit.box(self, Rect2(area.position + Vector2(5, 5), area.size), c.edge, 6)
	draw_rect(area, GRASS)
	var zone := 116.0
	var first: float = now.spot - 12.0 if close else 0.0
	var step := area.size.x / 50.0 if close else (area.size.x - 2 * zone) / 100.0
	var x := func(yard: float) -> float: return area.position.x + (0.0 if close else zone) + (yard - first) * step
	var last := first + 50 if close else 100.0
	for ten in range(0, 10):
		var from := maxf(ten * 10, first)
		var to := minf(ten * 10 + 10, last)
		if ten % 2 == 1 and to > from:
			draw_rect(Rect2(x.call(from), area.position.y, (to - from) * step, area.size.y), GRASS.darkened(0.12))
	if picked >= 0:
		var card: Dictionary = now.hand[picked]
		var left: float = x.call(now.spot + card.low - 0.5)
		draw_rect(Rect2(left, area.position.y, x.call(now.spot + card.high + 0.5) - left, area.size.y), Color("f4b41a", 0.9))
	for yard in range(int(ceilf(first)), int(last) + 1):
		var at: float = x.call(yard)
		if yard % 5 == 0:
			draw_line(Vector2(at, area.position.y), Vector2(at, area.end.y), Color(1, 1, 1, 0.8), 3 if yard % 10 == 0 else 2)
		else:
			for y in [area.position.y + 3, area.position.y + area.size.y * 0.36, area.position.y + area.size.y * 0.6, area.end.y - 11]:
				draw_line(Vector2(at, y), Vector2(at, y + 8), Color(1, 1, 1, 0.5), 2)
		if yard % 10 == 0 and yard > 0 and yard < 100 and at > area.position.x + 30 and at < area.end.x - 30:
			var number := yard if yard <= 50 else 100 - yard
			for y in [area.position.y + area.size.y * 0.19, area.end.y - area.size.y * 0.19]:
				var big := 50 if close else 40
				var half := Kit.width(Kit.HEAVY, str(number)[0] if yard < 50 else "0", big) + 5
				Kit.text(self, Kit.HEAVY, str(number)[0], at - 5, y, big, Color(1, 1, 1, 0.88), 1)
				Kit.text(self, Kit.HEAVY, "0", at + 5, y, big, Color(1, 1, 1, 0.88))
				if number != 50:
					var way := -1.0 if yard < 50 else 1.0
					var tip := at + way * (half + 16)
					draw_colored_polygon(PackedVector2Array([Vector2(tip, y), Vector2(tip - way * 10, y - 7), Vector2(tip - way * 10, y + 7)]), Color(1, 1, 1, 0.88))
	if not close:
		for side in 2:
			var end := Rect2(area.position.x if side == 0 else area.end.x - zone, area.position.y, zone, area.size.y)
			var color := Color("26389a") if side == 0 else Color("b93a2c")
			draw_rect(end, color)
			var points := 11
			for i in points:
				var y := end.position.y + end.size.y * i / points
				var tall := end.size.y / points / 2
				draw_colored_polygon(PackedVector2Array([Vector2(end.position.x, y + tall), Vector2(end.position.x, y), Vector2(end.get_center().x, y + tall * 0.0),
					Vector2(end.end.x, y), Vector2(end.end.x, y + tall), Vector2(end.get_center().x, y + tall)]), color.darkened(0.16))
			draw_line(Vector2(end.end.x if side == 0 else end.position.x, end.position.y), Vector2(end.end.x if side == 0 else end.position.x, end.end.y), Color.WHITE, 5)
			draw_set_transform(end.get_center(), -PI / 2 if side == 0 else PI / 2)
			Kit.text(self, Kit.HEAVY, [now.you, now.rival][side], 0, 0, 46 if side == 0 else 40, Color.WHITE, 0, end.size.y - 10)
			draw_set_transform(Vector2.ZERO)
	var ball: float = x.call(now.spot)
	var goal: float = x.call(now.spot + now.to_go)
	draw_line(Vector2(ball, area.position.y), Vector2(ball, area.end.y), Color("8fc7ff"), 5)
	draw_line(Vector2(goal, area.position.y), Vector2(goal, area.end.y), INK, 6)
	Kit.football(self, Vector2(ball, area.get_center().y), 60 if close else 48)
	draw_rect(area, c.edge, false, 5)


func _card(index: int, c: Dictionary) -> void:
	var card: Dictionary = now.hand[index]
	var play: Dictionary = Rules.PLAYS[card.family]
	var color := RUN if Rules.is_run(card.family) else PASS
	var up: float = lift[index]
	var area := card_rect(index)
	draw_set_transform(Vector2(0, -12) * up)
	Kit.box(self, Rect2(area.position + Vector2(5, 5) + Vector2(1, 9) * up, area.size), c.edge, 10)
	Kit.box(self, area, c.face, 10, 4, Color("f4b41a") if index == picked else c.edge)
	var at := area.position + Vector2(4, 4)
	var wide := area.size.x - 8
	Kit.box(self, Rect2(at, Vector2(wide, 60)), color, 6)
	Kit.text(self, Kit.HEAVY, Rules.NAMES[card.family], area.get_center().x, at.y + 20, 27, Color.WHITE, 0, wide - 12)
	# the player
	var photo := Rect2(at + Vector2(0, 40), Vector2(wide, 99))
	draw_rect(photo, color.darkened(0.3))
	draw_circle(Vector2(photo.get_center().x - 6, photo.position.y + 51), 46, color.lightened(0.12))
	Kit.player(self, card.family, Vector2(photo.get_center().x - 6, photo.end.y - 3), 92)
	Kit.symbol(self, card.family, photo.position + Vector2(24, 24), 32, Color.WHITE, color.darkened(0.3))
	var tired: bool = card.power < card.full_power
	var chip := Rect2(photo.end.x - 66, photo.position.y, 66, 50)
	Kit.box(self, chip, c.tag, 0)
	Kit.text(self, Kit.MEDIUM, Rules.LEADS[card.family], chip.get_center().x, chip.position.y + 13, 20, Color.WHITE, 0, 64)
	Kit.text(self, Kit.HEAVY, str(card.power), chip.get_center().x, chip.position.y + 34, 28, Color("ff8a7a") if tired else Color.WHITE, 0)
	if shields:
		for good in 2:
			var scheme: int = Rules.OPPOSITES[card.family] if good == 1 else card.family
			var tile := Rect2(photo.position.x + 6 if good == 1 else photo.end.x - 42, photo.end.y - 41, 34, 36)
			Kit.box(self, tile, Color("2f8f4e") if good == 1 else Color("c22f24"), 5, 2, Color.WHITE)
			Kit.shield(self, scheme, tile.get_center(), 30, RUN if Rules.is_run(scheme) else PASS, Color.WHITE)
	# where it lands
	var y := photo.end.y
	var words := "%d TO %d" % [card.low, card.high]
	var span := Kit.width(Kit.HEAVY, words, 44) + 8 + Kit.width(Kit.BOLD, "YARDS", 20)
	var left := area.get_center().x - span / 2
	Kit.text(self, Kit.HEAVY, words, left, y + 24, 44, c.number)
	Kit.text(self, Kit.BOLD, "YARDS", left + span, y + 31, 20, c.quiet, 1)
	var bar := Rect2(area.position.x + 40, y + 48, area.size.x - 80, 16)
	Kit.box(self, bar.grow(2), c.track, 3, 2, c.edge)
	var step: float = bar.size.x / (play.high - play.low + 1)
	Kit.box(self, Rect2(bar.position.x + (card.low - play.low) * step, bar.position.y - 4, (card.high - card.low + 1) * step, 24), c.window, 3, 3, c.edge)
	Kit.text(self, Kit.BOLD, str(play.low), bar.position.x - 8, bar.get_center().y, 20, c.quiet, 1)
	Kit.text(self, Kit.BOLD, str(play.high), bar.end.x + 8, bar.get_center().y, 20, c.quiet)
	# chances down the left, stamina along the bottom row's right for a run, beside its name for all
	var rows := chances(card)
	for i in rows.size():
		var line := y + 82 + i * 20
		Kit.text(self, Kit.MEDIUM, rows[i][0], area.position.x + 14, line, 20, c.quiet)
		Kit.text(self, Kit.BOLD, "%d%%" % rows[i][1], area.end.x - 48, line, 21, c.words, 1)
	for pip in 4:  # stamina: a battery up the card's right side
		var spot := Rect2(area.end.x - 34, y + 121 - pip * 15, 20, 12)
		var full := clampf(card.half_bars / 2.0 - pip, 0, 1)
		draw_rect(spot, c.track)
		draw_rect(Rect2(spot.position, Vector2(20 * full, 12)), Color("3fae5a"))
		draw_rect(spot, c.edge, false, 2)
	if card.effect:
		var band := Rect2(at.x, area.end.y - 46, wide, 42)
		var lit: bool = card.effect_on
		Kit.box(self, band, INK if not dark else Color("e9d6a8"), 5)
		if not lit:
			Kit.box(self, band, Color("8c8a86") if not dark else Color("5b6390"), 5)
		var ink := Color.WHITE if not dark or not lit else INK
		Kit.text(self, Kit.HEAVY, card.effect, area.get_center().x, band.position.y + 12, 20, ink, 0)
		Kit.text(self, Kit.MEDIUM, Rules.effect_line(card.family, card.effect), area.get_center().x, band.position.y + 31, 20, ink, 0, wide - 8)
	draw_set_transform(Vector2.ZERO)


## Today's basic matrix, above the card it belongs to.
func _matrix(card: Dictionary, c: Dictionary) -> void:
	var over := card_rect(picked)
	var wide := 330.0
	var tall := 186.0
	var area := Rect2(clampf(over.get_center().x - wide / 2, safe.position.x + 4, safe.end.x - wide - 4), over.position.y - 20 - tall, wide, tall)
	# slide it sideways just enough to leave the ball and the window in sight
	var from := _yard_x(now.spot) - 36
	var to := _yard_x(now.spot + card.high + 0.5) + 10
	if area.position.x < to and area.end.x > from:
		var left := from - wide
		var right := to
		var go_left := left >= safe.position.x and (area.position.x - left < right - area.position.x or right + wide > safe.end.x - 4)
		area.position.x = left if go_left else right
	Kit.box(self, Rect2(area.position + Vector2(5, 5), area.size), c.edge, 8)
	Kit.box(self, area, c.face, 8, 4, c.edge)
	var play: Dictionary = Rules.PLAYS[card.family]
	var name := "LOSS" if Rules.is_run(card.family) else "SACK"
	var lines := ["BIG PLAY %d%%: %d TO %d MORE YARDS" % [card.big_play, play.big_yards[0], play.big_yards[1]],
		"%s %d%%: LOSE %d TO %d YARDS" % [name, card.loss, play.loss_yards[0], play.loss_yards[1]], "USES %d SECONDS" % card.seconds]
	for i in 3:
		Kit.text(self, Kit.MEDIUM, lines[i], area.get_center().x, area.position.y + 20 + i * 22, 20, c.words, 0, wide - 20)
	var cell := Vector2((wide - 24) / 2, 50)
	for scheme in 4:
		var rating := Rules.play_rating(card.family, scheme)
		var spot := Rect2(area.position + Vector2(10 + (scheme % 2) * (cell.x + 4), 78 + (scheme / 2) * (cell.y + 4)), cell)
		Kit.box(self, spot, {GOOD = Color("2f8f4e"), BAD = Color("c22f24"), OK = Color("6d7290")}[rating], 4)
		Kit.shield(self, scheme, spot.position + Vector2(20, 25), 34, RUN if Rules.is_run(scheme) else PASS, Color.WHITE)
		Kit.text(self, Kit.HEAVY, rating, spot.position.x + 40, spot.position.y + 14, 21, Color.WHITE)
		Kit.text(self, Kit.MEDIUM, Rules.NAMES[scheme] + " D", spot.position.x + 40, spot.position.y + 36, 20, Color.WHITE, -1, cell.x - 42)
