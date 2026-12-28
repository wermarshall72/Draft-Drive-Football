extends "res://looks/look.gd"
## Look 3, GAME DAY POSTER: a sunny printed programme. The field runs up the side; four wide trading cards sit two by two.
## Every yard is a box on the card, so the window is a row of filled boxes. A picked card turns its picture into its matrix.

const INK := Color("1c2246")
const PAPER := Color("f7ecd0")
const SAND := Color("e9d6a8")
const RUN := Color("d8412f")
const PASS := Color("2867b8")
const WINDOW := Color("f4b41a")
const QUIET := Color("5b5f7d")
const TIRED := Color("c4261d")
const GRASS := Color("4f9a57")


func _field() -> Rect2:
	return Rect2(safe.position.x, safe.position.y, 196 if phone else 230, safe.size.y)


func card_rect(index: int) -> Rect2:
	var gap := 18.0
	var left := _field().end.x + gap
	var top := safe.position.y + (56 if phone else 76)
	var one := Vector2((safe.end.x - left - gap - 4) / 2, (safe.end.y - top - gap - 4) / 2)
	return Rect2(Vector2(left + (index % 2) * (one.x + gap), top + (index / 2) * (one.y + gap)), one)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), SAND)
	var sun := Vector2(size.x * 0.6, size.y * 0.5)
	for i in 24:
		var a := TAU * (i + 0.3) / 24
		draw_colored_polygon(PackedVector2Array([sun, sun + Vector2.from_angle(a) * size.x, sun + Vector2.from_angle(a + TAU / 48) * size.x]), Color("f3e3ba"))
	_field_strip()
	_score()
	for i in 4:
		if i != picked:
			_card(i)
	if picked >= 0:
		_card(picked)


func _score() -> void:
	var left := _field().end.x + 18
	var right := safe.end.x
	var tall := 44.0 if phone else 58.0
	var mid := safe.position.y + tall / 2
	Kit.text(self, Kit.HEAVY, "%s & %d" % [Kit.ordinal(now.down), now.to_go], left, mid, 50, INK)
	Kit.text(self, Kit.BOLD, "%s  %s" % [now.half, now.clock], left + 236, mid, 24, INK)
	var x := right
	for side in [[now.rival, now.score[1], RUN.darkened(0.12)], [now.you, now.score[0], Color("26389a")]]:
		var wide := Kit.width(Kit.BOLD, side[0], 24) + 76
		x -= wide
		Kit.box(self, Rect2(x, mid - 22, wide, 44), side[2], 0)
		Kit.text(self, Kit.BOLD, side[0], x + 14, mid, 24, PAPER)
		Kit.text(self, Kit.HEAVY, str(side[1]), x + wide - 14, mid, 34, PAPER, 1)
		x -= 10


func _field_strip() -> void:
	var area := _field()
	Kit.box(self, Rect2(area.position + Vector2(5, 5), area.size), INK, 6)
	Kit.box(self, area, GRASS, 6)
	# about 40 yards, driving up the page
	var from: float = now.spot - 9.0
	var step := area.size.y / 40.0
	var y := func(yard: float) -> float: return area.end.y - (yard - from) * step
	for ten in range(0, 11):
		var bottom: float = y.call(ten * 10)
		if ten % 2 == 0:
			var top := maxf(area.position.y, y.call(ten * 10 + 10))
			bottom = minf(bottom, area.end.y)
			if bottom > top:
				draw_rect(Rect2(area.position.x, top, area.size.x, bottom - top), GRASS.darkened(0.09))
	for i in range(4):
		if lift[i] > 0:
			var card: Dictionary = now.hand[i]
			var top: float = y.call(now.spot + card.high + 0.5)
			draw_rect(Rect2(area.position.x, top, area.size.x, y.call(now.spot + card.low - 0.5) - top), Color(WINDOW, lift[i]))
	for five in range(0, 21):
		var at: float = y.call(five * 5)
		if at > area.position.y + 4 and at < area.end.y - 4:
			draw_line(Vector2(area.position.x, at), Vector2(area.end.x, at), Color(PAPER, 0.75), 2.5)
			if five % 2 == 0 and at > area.position.y + 22 and at < area.end.y - 22:
				var ahead: float = five * 5 + 1 - now.spot
				var inside: bool = picked >= 0 and ahead > now.hand[picked].low - 1.6 and ahead < now.hand[picked].high + 1.6
				var number := five * 5 if five <= 10 else 100 - five * 5
				Kit.text(self, Kit.HEAVY, str(number), area.position.x + 14, at - 17, 28, INK if inside else Color(PAPER, 0.9))
	var line: float = y.call(now.spot + now.to_go)
	draw_rect(Rect2(area.position.x, line - 4, area.size.x, 8), INK)
	Kit.box(self, Rect2(area.end.x - 112, line - 32, 112, 30), INK, 0)
	Kit.text(self, Kit.BOLD, "1ST DOWN", area.end.x - 56, line - 17, 20, PAPER, 0, 108)
	Kit.football(self, Vector2(area.get_center().x, y.call(now.spot)), 56, -PI / 2)
	Kit.box(self, Rect2(area.position + Vector2(12, area.size.y - 58), Vector2(area.size.x - 24, 46)), PAPER, 4, 3, INK)
	Kit.text(self, Kit.BOLD, "PLAYBOOK", area.get_center().x, area.end.y - 35, 22, INK, 0)


func _card(index: int) -> void:
	var card: Dictionary = now.hand[index]
	var play: Dictionary = Rules.PLAYS[card.family]
	var color := RUN if Rules.is_run(card.family) else PASS
	var up: float = lift[index]
	var area := card_rect(index)
	draw_set_transform(Vector2(-3, -5) * up)
	Kit.box(self, Rect2(area.position + Vector2(5, 5) + Vector2(5, 6) * up, area.size), INK, 6)
	Kit.box(self, area, PAPER, 6, 4, INK)
	var foot := 62.0 if phone else 72.0
	var photo := Rect2(area.position + Vector2(12, 12), Vector2(area.size.x * 0.43, area.size.y - foot - 20))
	draw_rect(photo, color)
	if up < 0.5:
		_photo(card, photo, color)
	else:
		_matrix(card, photo)
	# the words
	var x := photo.end.x + 14
	var room := area.end.x - 14 - x
	var top := area.position.y + 12
	Kit.symbol(self, card.family, Vector2(x + 13, top + 14), 26, color, PAPER, WINDOW)
	Kit.text(self, Kit.HEAVY, Rules.NAMES[card.family], x + 38, top + 14, 25, INK, -1, room - 38)
	Kit.text(self, Kit.HEAVY, "%d TO %d" % [card.low, card.high], x, top + 57, 50, INK, -1, room)
	var rows := chances(card)
	var from := top + 92
	var gap := (photo.end.y - from) / 3
	for i in rows.size():
		var y := from + gap * (i + 0.5)
		Kit.text(self, Kit.MEDIUM, rows[i][0], x, y, 20, QUIET)
		Kit.text(self, Kit.BOLD, "%d%%" % rows[i][1], x + room, y, 24, INK, 1)
	# every yard in its range
	var count: int = play.high - play.low + 1
	var bar := Rect2(area.position.x + 46, area.end.y - foot + 2, area.size.x - 92, 24)
	var one := bar.size.x / count
	for i in count:
		var yard: int = play.low + i
		var inside: bool = yard >= card.low and yard <= card.high
		draw_rect(Rect2(bar.position.x + i * one + 1.5, bar.position.y, one - 3, bar.size.y), WINDOW if inside else SAND)
		draw_rect(Rect2(bar.position.x + i * one + 1.5, bar.position.y, one - 3, bar.size.y), INK if inside else Color(INK, 0.35), false, 2.5 if inside else 1.5)
	Kit.text(self, Kit.BOLD, str(play.low), bar.position.x - 8, bar.get_center().y, 20, QUIET, 1)
	Kit.text(self, Kit.BOLD, str(play.high), bar.end.x + 8, bar.get_center().y, 20, QUIET)
	if up >= 0.5:
		var loss := "LOSS" if Rules.is_run(card.family) else "SACK"
		var parts := ["BIG PLAY +%d TO %d" % play.big_yards, "%s %d%%: -%d TO -%d" % [loss, card.loss, play.loss_yards[0], play.loss_yards[1]], "%d SEC" % card.seconds]
		var left := area.position.x + 14
		Kit.text(self, Kit.MEDIUM, parts[0], left, area.end.y - 21, 20, INK)
		Kit.text(self, Kit.MEDIUM, parts[1], area.get_center().x + 36, area.end.y - 21, 20, INK, 0)
		Kit.text(self, Kit.MEDIUM, parts[2], area.end.x - 14, area.end.y - 21, 20, INK, 1)
		if Kit.width(Kit.MEDIUM, "   ".join(parts), 20) > area.size.x - 28:
			Kit.problems["poster: details too long"] = true
	elif card.effect:
		var ink := INK if card.effect_on else QUIET
		Kit.text(self, Kit.MEDIUM, "%s: %s" % [card.effect, Rules.effect_line(card.family, card.effect)], area.get_center().x, area.end.y - 21, 20, ink, 0, area.size.x - 24)
	draw_set_transform(Vector2.ZERO)


func _photo(card: Dictionary, photo: Rect2, color: Color) -> void:
	var center := photo.position + Vector2(photo.size.x * 0.61, photo.size.y * 0.5)
	draw_circle(center, minf(photo.size.y * 0.42, photo.end.x - center.x - 4), color.lightened(0.28))
	Kit.player(self, card.family, Vector2(center.x, photo.end.y - 2), photo.size.y * 0.94)
	Kit.text(self, Kit.BOLD, Rules.LEADS[card.family], photo.position.x + 10, photo.position.y + 18, 20, PAPER)
	var tired: bool = card.power < card.full_power
	if tired:
		draw_rect(Rect2(photo.position + Vector2(6, 32), Vector2(54, 36)), PAPER)
	Kit.text(self, Kit.HEAVY, str(card.power), photo.position.x + 10, photo.position.y + 50, 36, TIRED if tired else PAPER)
	for bar in 4:
		var full := clampf(card.half_bars / 2.0 - bar, 0, 1)
		var pip := Rect2(photo.position.x + 10, photo.end.y - 22 - bar * 17, 24, 12)
		draw_rect(pip, color.darkened(0.45))
		draw_rect(Rect2(pip.position, Vector2(24 * full, 12)), PAPER)


func _matrix(card: Dictionary, photo: Rect2) -> void:
	var cell := Vector2(photo.size.x - 6, photo.size.y - 6) / 2
	draw_rect(photo, INK)
	for scheme in 4:
		var rating := Rules.play_rating(card.family, scheme)
		var spot := Rect2(photo.position + Vector2(2 + (scheme % 2) * (cell.x + 2), 2 + (scheme / 2) * (cell.y + 2)), cell)
		draw_rect(spot, {GOOD = Color("2f8f4e"), BAD = Color("c22f24"), OK = Color("7b7f98")}[rating])
		Kit.shield(self, scheme, Vector2(spot.get_center().x, spot.position.y + cell.y * 0.27), cell.y * 0.44, RUN if Rules.is_run(scheme) else PASS, PAPER)
		Kit.text(self, Kit.HEAVY, rating, spot.get_center().x, spot.position.y + cell.y * 0.63, 22, PAPER, 0)
		Kit.text(self, Kit.MEDIUM, Rules.NAMES[scheme], spot.get_center().x, spot.position.y + cell.y * 0.86, 20, PAPER, 0, cell.x)
