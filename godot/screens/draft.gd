extends "res://screens/page.gd"
## DRAFT: your two coaches along the top, your eight positions down the left, and three players to pick from. One is highlighted first, then
## drafted. Someone you have shows his whole card.

const LIST := 250.0
const GAP := 14.0

var view := {}  # the run's draft_view
var on := -1  # who is highlighted
var tapped := -1  # the one of yours whose card a tap opened


func look() -> void:
	if view.get("number", 0) != host.run.draft_view().number:
		on = -1
	view = host.run.draft_view()


func _list_rect() -> Rect2:
	var y := p.safe.position.y + (58.0 if p.phone else 66.0) + 12 + (48.0 if p.phone else 56.0) + 14
	return Rect2(p.safe.position.x, y, LIST, p.safe.end.y - 6 - y)


func _area() -> Rect2:
	var list := _list_rect()
	return Rect2(list.end.x + GAP, list.position.y, p.safe.end.x - 8 - list.end.x - GAP, list.size.y - GAP - (72.0 if p.phone else 64.0))


func _button() -> Rect2:
	var area := _area()
	return Rect2(area.position.x, area.end.y + GAP, area.size.x, 72.0 if p.phone else 64.0)


func _row(i: int) -> Rect2:
	var area := _list_rect()
	var step := (area.size.y + 6) / 8
	return Rect2(area.position.x, area.position.y + i * step, area.size.x, step - 6)


func card_spots() -> Array:
	var area := _area()
	var wide := (area.size.x - 2 * GAP) / 3
	return range(3).map(func(i): return {id = ["player", i], rect = Rect2(area.position.x + i * (wide + GAP), area.position.y, wide, area.size.y)})


func spots() -> Array:
	return [pause_spot(), {id = ["draft"], rect = _button()}] + range(view.team.size()).map(func(i): return {id = ["yours", i], rect = _row(i)})


func press(id: Array) -> void:
	var was := tapped
	tapped = id[1] if id and id[0] == "yours" and touching else -1
	if id and id[0] == "player" and was < 0:
		on = id[1]
	elif id == ["draft"] and on >= 0:
		decide("draft", [on])
	redraw()


## Which of yours is looked at.
func _seen() -> int:
	return over[1] if over and over[0] == "yours" else tapped


func paint(p: Parts) -> void:
	p.turf()
	p.top_row(58.0 if p.phone else 66.0, "DRAFT YOUR " + view.position, "PICK %d OF 8" % view.number, 0, {}, "DRAFT", false, state(["pause"]))
	var half := (p.safe.size.x - 8 - GAP) / 2
	var tall := 48.0 if p.phone else 56.0
	for i in 2:
		_head(p, Rect2(p.safe.position.x + i * (half + GAP), _list_rect().position.y - 14 - tall, half, tall), view.heads[i])
	for i in 8:
		_paint_row(p, _row(i), i)
	p.wide_button(_button(), "DRAFT %s %s" % [view.choices[on].perk, view.position] if on >= 0 else "PICK A PLAYER", "", true, on < 0, "", state(["draft"]))


func paint_card(p: Parts, id: Array, r: Rect2, _hot: bool) -> void:
	player(p, r, view.choices[id[1]], view, id[1] == on)


## The whole card of someone you have, beside his row.
func paint_top(p: Parts) -> void:
	var seen := _seen()
	if seen < 0:
		return
	var area := _area()
	p.poly(p.slant(area, 8), Color(0.05, 0.07, 0.08, 0.32))
	var card := Rect2(area.position.x + 26, area.position.y, (area.size.x - 2 * GAP) / 3, area.size.y)
	var row := _row(seen).get_center().y
	p.draw_colored_polygon(PackedVector2Array([Vector2(_list_rect().end.x + 6, row), Vector2(card.position.x + 6, row - 16), Vector2(card.position.x + 6, row + 16)]), Parts.GOLD)
	player(p, card, view.team[seen], view.team[seen], true)


## A coach you hired: his face, name, and one line, so the picks can be built around him.
static func _head(p: Parts, r: Rect2, coach: Dictionary) -> void:
	p.panel(r)
	p.coach_head(Rect2(r.position + Vector2(9, 3), Vector2(r.size.y - 2, r.size.y - 6)), coach.name)
	var x := r.position.x + r.size.y + 18
	p.loud(coach.name, x, r.get_center().y, 25, Parts.GOLD, -1, 0)
	x += Kit.width(p.lean, coach.name, 25) + 16
	p.tagged(coach.when, coach.line, Rect2(x, r.get_center().y - 11, r.end.x - x - 6, 22), -1, 1, 22)


func _paint_row(p: Parts, r: Rect2, i: int) -> void:
	if i >= view.team.size():
		p.empty_position(r, (Rules.LEADS + Rules.DEFENDERS)[i], i == view.team.size())
		return
	var who: Dictionary = view.team[i]
	var seen := i == _seen()
	p.poly(p.slant(r, 5), Parts.TILE_GRAY, Parts.GOLD if seen else Color(1, 1, 1, 0.6), 4 if seen else 2)
	var photo := Rect2(r.position + Vector2(3, 2), Vector2(54, r.size.y - 4))
	p.draw_colored_polygon(p.slant(photo, 4), Parts.flat(Parts.side_color(who.side == "defense")))
	p.bust(Parts.face_name(who.perk, who.side == "defense"), Rect2(photo.position + Vector2(2, 0), photo.size))
	var x := photo.end.x + 12
	var middle := r.get_center().y
	Kit.text(p, Kit.BOLD, who.position, x, middle - 10, 20, Parts.QUIET)
	Kit.text(p, Kit.BOLD, who.perk, x, middle + 10, 20, Color.WHITE, -1, r.end.x - 50 - x)
	p.loud(str(who.now), r.end.x - 8, middle, 28, Color.WHITE, 1, 0)


## A player's whole card. "about" says which side and play he is for: a draft_view, or himself.
static func player(p: Parts, r: Rect2, who: Dictionary, about: Dictionary, hot: bool) -> void:
	p.panel(r, Parts.FACE, hot)
	var stats := 36.0 if p.phone else 42.0
	var photo := r.size.y - 3 * stats - 72
	p.big_player(r, photo, who, about, hot)
	var color := Parts.side_color(about.side == "defense")
	p.name_band(r, photo - 24, 42, "%s %s" % [who.perk, about.position], color if hot else Parts.faded(color))
	p.one_or_two(who.when, who.line, Rect2(r.position.x + 12, r.position.y + photo + 20, r.size.x - 22, r.size.y - 3 * stats - 8 - photo - 21))
	for i in 3:
		p.stat(Rect2(r.position.x + 10 + 2 - i, r.end.y - 7 - (3 - i) * stats, r.size.x - 18, stats - 4), who.stats[i])
