extends "res://screens/page.gd"
## DEPTH CHART: everyone you have on one page. Head coaches at the left, your eight in two rows, assistants along the bottom.

const Items = preload("res://rules/shop_items.gd")
const STAFF := 190.0

var view := {}  # the run's team_view


func look() -> void:
	view = host.run.team_view()


## How large a player's card is, here and in the shop.
static func card_size(p: Parts) -> Vector2:
	var tall := p.safe.size.y - 18 - p.top_tall() - _strip(p) - 32
	return Vector2((p.safe.size.x - 8 - STAFF - 14 - 30) / 4, (tall - 10) / 2)


static func _strip(p: Parts) -> float:
	return 66.0 if p.phone else 78.0


func spots() -> Array:
	return [{id = ["close"], rect = p.back_rect()}]


func press(id: Array) -> void:
	if id == ["close"]:
		host.close()


func escape() -> void:
	host.close()


func paint(p: Parts) -> void:
	p.turf()
	p.back_row("DEPTH CHART", "EVERYONE YOU HAVE", state(["close"]))
	var s := p.safe
	var y := s.position.y + p.top_tall() + 12
	var strip := _strip(p)
	var end := s.end.y - 6 - strip - 32
	var card := card_size(p)
	var tall := card.y
	for i in 2:
		_head(p, Rect2(s.position.x, y + i * (tall + 10), STAFF, tall), view.heads[i], i == 1)
	for i in 8:
		player_card(p, Rect2(Vector2(s.position.x + STAFF + 14 + i % 4 * (card.x + 10), y + i / 4 * (tall + 10)), card), view.players[i])
	_assistants(p, Rect2(s.position.x, end + 32, s.size.x - 8, strip))


static func _head(p: Parts, r: Rect2, coach: Dictionary, defense: bool) -> void:
	p.panel(r)
	p.coach_photo(p.strip(r, 2, r.size.y - 92), Rect2(r.position + Vector2(8, 6), Vector2(r.size.x - 10, r.size.y - 98)), coach.name, true)
	p.name_band(r, r.size.y - 108, 34, coach.name, Parts.side_color(defense), 25)
	p.tagged_in(coach, Rect2(r.position.x + 8, r.end.y - 70, r.size.x - 14, 64), 0)


## Everything about one of your players. The shop opens the same card.
static func player_card(p: Parts, r: Rect2, who: Dictionary) -> void:
	p.panel(r)
	var wide := r.size.x
	var defense: bool = who.side == "defense"
	var photo := 52.0 if p.phone else 74.0
	p.draw_colored_polygon(p.strip(r, 2, photo, 0, 0.36), Parts.flat(Parts.side_color(defense)))
	p.bust(Parts.face_name(who.perk, defense), Rect2(r.position + Vector2(10, 3), Vector2(wide * 0.36 - 6, photo - 3)))
	if p.phone:
		var middle := r.position.x + wide * 0.68
		p.squeeze(p.lean, who.perk, middle, r.position.y + 18, 23, Color.WHITE, wide * 0.6)
		Kit.text(p, Kit.BOLD, who.position, middle, r.position.y + 40, 21, Parts.QUIET, 0)
	else:
		p.stack([[who.perk, p.lean, 24, Color.WHITE], [who.position, Kit.BOLD, 21, Parts.QUIET]], Rect2(r.position.x + wide * 0.38, r.position.y + 2, wide * 0.6, photo - 2))
	var tall := 22.0 if p.phone else 25.0
	for i in 3:
		var one: Array = who.stats[i]
		var row := Rect2(r.position.x + 7, r.position.y + photo + 2 + i * tall, wide - 12, tall - 3)
		p.draw_rect(row, Parts.WELL)
		Kit.text(p, Kit.BOLD, one[0], row.position.x + 7, row.get_center().y, 20, Parts.QUIET)
		Kit.text(p, Kit.BOLD, one[1], row.end.x - (24 if one[2] else 7), row.get_center().y, 21, Color.WHITE, 1)
		if one[2]:
			p.arrow(Vector2(row.end.x - 12, row.get_center().y), 12, one[2] > 0, Parts.BARS if one[2] > 0 else Parts.TIRED)
	var from := r.position.y + photo + 3 * tall + 2
	var low := 42.0 if who.upgrades else 0.0
	p.tagged_in(who, Rect2(r.position.x + 8, from, wide - 14, r.end.y - from - low - 2), 0)
	if low:
		var bought: String = ", ".join(who.upgrades.map(func(one): return one.line + (" X%d" % one.count if one.count > 1 else "")))
		if Parts.break_lines(Kit.BOLD, bought, 20, (wide - 12) / 0.8).size() > 2:  # a long list is added up
			bought = ", ".join(who.summed)
		p.draw_colored_polygon(p.strip(r, r.size.y - low - 1, r.size.y - 3), Parts.GOLD)
		p.stack([[bought, Kit.BOLD, 20, Parts.BLACK]], Rect2(r.position.x + 7, r.end.y - low - 1, wide - 12, low), 0, 0.8, 0.88)


func _assistants(p: Parts, area: Rect2) -> void:
	var wide := (area.size.x - 32) / Items.MOST_COACHES
	var tab := Rect2(area.position.x + 6, area.position.y - 25, wide - 6, 26)  # the shop's tab
	p.poly(p.slant(tab, 5), Parts.PLUM, Color.WHITE, 3)
	Kit.text(p, Kit.BOLD, "ASSISTANT COACHES", tab.get_center().x + 2, tab.get_center().y - 1, 21, Color.WHITE, 0, tab.size.x)
	for i in Items.MOST_COACHES:
		var r := Rect2(area.position.x + i * (wide + 8), area.position.y, wide, area.size.y)
		if i >= view.coaches.size():
			p.open_spot(r)
			continue
		var one: Dictionary = view.coaches[i]
		p.poly(p.cut(r, 8), Parts.TILE_GRAY, Color(1, 1, 1, 0.6), 2)
		var photo := Rect2(r.position + Vector2(2, 2), Vector2(42, r.size.y - 4))
		p.draw_rect(photo, Parts.flat(Parts.side_color(Parts.coach_defends(one.name))))
		p.art(Parts.assistant_art(one.name), photo.grow(-3))
		p.squeeze(Kit.BOLD, one.name, (photo.end.x + r.end.x) / 2 + 2, r.position.y + 13, 20, Color.WHITE, r.end.x - photo.end.x - 8)
		p.tagged_in(one, Rect2(photo.end.x + 7, r.position.y + 24, r.end.x - photo.end.x - 11, r.size.y - 26))
