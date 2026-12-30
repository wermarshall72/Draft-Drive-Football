extends RefCounted
## The SHOP. A picture for now: no input. An offer is drawn by offer.gd.

const Parts = preload("res://parts/screen_parts.gd")
const Kit = preload("res://parts/kit.gd")
const Perks = preload("res://rules/perks.gd")
const Items = preload("res://rules/shop_items.gd")
const Offer = preload("res://screens/offer.gd")
const SECTIONS := ["TEAM", "PLAYBOOK"]


## {body, top, foot (heights), team, playbook, right, offer (its size)}. A phone's buttons are 72 tall: 44 points.
static func places(p: Parts) -> Dictionary:
	var made := {top = 58.0 if p.phone else 66.0, foot = 72.0 if p.phone else 64.0, right = 424.0 if p.phone else 414.0}
	var gap := 10.0
	var body := Rect2(p.safe.position.x, p.safe.position.y + made.top + gap + 4, p.safe.size.x - 8, p.safe.size.y - made.top - made.foot - 2 * gap - 7)
	made.body = body
	var wide: float = (body.size.x - made.right - 2 * gap) / 2
	for i in 2:
		made[SECTIONS[i]] = Rect2(body.position.x + i * (wide + gap), body.position.y, wide, body.size.y)
	made.side = Rect2(body.end.x - made.right, body.position.y, made.right, body.size.y)
	made.offer = Vector2((wide - 28) / 2, (body.size.y - 28 - 4 - 14) / 3)
	return made


static func slot_rect(at: Dictionary, section: String, slot: int) -> Rect2:
	var area: Rect2 = at[section]
	return Rect2(area.position + Vector2(10 + slot % 2 * (at.offer.x + 10), 28 + slot / 2 * (at.offer.y + 7)), at.offer)


## "moment" is {view, and maybe: pointed ([section, slot]) and after (the shop with it bought), coach (which of yours is selected)}.
static func paint(p: Parts, moment: Dictionary) -> void:
	var view: Dictionary = moment.view
	var at := places(p)
	p.turf()
	_top(p, at, view)
	for section in SECTIONS:
		p.section(at[section])
		var shown: Dictionary = view.sections[section]
		var first := slot_rect(at, section, 0)
		if section == "TEAM":
			var tab := Rect2(first.position.x + 6, first.position.y - 27, first.size.x - 6, 28)
			p.poly(p.slant(tab, 5), Parts.PLUM, Color.WHITE, 3)
			Kit.text(p, Kit.BOLD, "ASSISTANT COACH", tab.get_center().x + 2, tab.get_center().y - 1, 21, Color.WHITE, 0, tab.size.x)
		for slot in shown.offers.size():
			var offer: Dictionary = shown.offers[slot]
			var hot: bool = moment.get("pointed", []) == [section, slot]
			Offer.paint(p, slot_rect(at, section, slot), offer, _face(view, offer), hot)
		p.loud(section, slot_rect(at, section, 1 if section == "TEAM" else 0).position.x + 8, first.position.y - 14, 24)
		for i in shown.locked:
			var slot: int = shown.offers.size() + i
			var cost: int = Items.SLOT_COSTS[slot - Items.SLOTS]
			p.locked_slot(slot_rect(at, section, slot), slot + 1, cost, view.ap >= cost and i == 0)
	_right(p, at.side, view, moment.get("coach", -1))
	_foot(p, at, view)
	if moment.has("pointed"):
		var from := slot_rect(at, moment.pointed[0], moment.pointed[1])
		var offer: Dictionary = view.sections[moment.pointed[0]].offers[moment.pointed[1]]
		if offer.kind == "UPGRADE":
			upgrade_box(p, from, _player(view, offer), _player(moment.after, offer), offer)
		else:
			transfer_box(p, at, from, offer, _player(moment.after, offer))


static func _player(view: Dictionary, offer: Dictionary) -> Dictionary:
	return view.players.filter(func(one): return one.side == offer.side and one.family == offer.family)[0]


static func _face(view: Dictionary, offer: Dictionary) -> String:
	if offer.kind == "UPGRADE":
		return Parts.face_name(_player(view, offer).perk, offer.side == "defense")
	return Parts.face_name(offer.player.perk, offer.side == "defense") if offer.kind == "TRANSFER" else ""


static func _top(p: Parts, at: Dictionary, view: Dictionary) -> void:
	var y := p.safe.position.y
	p.title("SHOP", "WEEK %d, DAY %d" % [view.week, view.day])
	p.pause_button(at.top)
	var end := p.safe.end.x - 112
	var ap := Rect2(end - 142, y, 126, at.top)
	p.panel(ap)
	var wide := Kit.width(p.lean, str(view.ap), 40) + 34
	p.loud(str(view.ap), ap.get_center().x + 3 - wide / 2, ap.get_center().y, 40, Parts.GOLD, -1, 0)
	Kit.text(p, Kit.BOLD, "AP", ap.get_center().x + 5 + wide / 2, ap.get_center().y + 6, 23, Parts.GOLD, 1)
	var rival := Rect2(ap.position.x - 16 - 372, y, 372, at.top)
	p.rival_box(rival, view.rival)
	var left := p.safe.position.x + 168
	p.season_strip(Rect2(left, y, rival.position.x - 14 - left, at.top), view.season)


static func _right(p: Parts, area: Rect2, view: Dictionary, chosen: int) -> void:
	p.section(area)
	var x := area.position.x + 12
	p.loud("YOUR PLAYERS", x + 6, area.position.y + 15, 24)
	Kit.text(p, Kit.BOLD, "POWER", area.end.x - 10, area.position.y + 15, 20, Parts.QUIET, 1)
	var tile := Vector2((area.size.x - 24 - 18) / 4, 56 if p.phone else 68)
	for i in 8:
		p.player_tile(Rect2(Vector2(x + i % 4 * (tile.x + 6), area.position.y + 30 + i / 4 * (tile.y + 6)), tile), view.players[i])
	var y := area.position.y + 30 + 2 * tile.y + 12
	p.loud("YOUR COACHES", x + 4, y + 13, 24)
	Kit.text(p, Kit.BOLD, "%d OF %d" % [view.coaches.size(), view.most_coaches], area.end.x - 12, y + 13, 21, Parts.QUIET, 1)
	y += 27
	var row: float = (area.end.y - 4 - y) / view.most_coaches
	for i in view.most_coaches:
		coach_row(p, Rect2(x, y + i * row, area.size.x - 24, row - 5), view.coaches[i] if i < view.coaches.size() else {}, i == chosen)
	if chosen >= 0:  # large enough for a thumb, over the end of his row
		var tall := 72.0 if p.phone else 58.0
		var sell := Rect2(area.end.x - 142, clampf(y + (chosen + 0.5) * row - tall / 2 - 2, y, area.end.y - tall - 6), 124, tall)
		p.panel(sell, Parts.BAD)
		Kit.text(p, p.lean, "SELL", sell.get_center().x + 3, sell.get_center().y - 12, 27, Color.WHITE, 0)
		Kit.text(p, p.lean, "+%d AP" % view.coaches[chosen].sell, sell.get_center().x + 3, sell.get_center().y + 15, 22, Parts.GOLD, 0)


## A coach you own: picture, name, and line. Selling him comes with selecting him.
static func coach_row(p: Parts, r: Rect2, coach: Dictionary, chosen: bool) -> void:
	if not coach:
		p.poly(p.cut(r, 8), Color(Parts.WELL, 0.55), Color(1, 1, 1, 0.14), 2)
		Kit.text(p, Kit.BOLD, "OPEN SPOT", r.get_center().x, r.get_center().y, 21, Color("8d97a0"), 0)
		return
	p.poly(p.cut(r, 8), Parts.TILE_GRAY, Parts.GOLD if chosen else Color(1, 1, 1, 0.6), 4 if chosen else 2)
	var side := minf(r.size.y - 4, 52)
	var photo := Rect2(r.position + Vector2(2, 2), Vector2(side, r.size.y - 4))
	p.draw_rect(photo.grow_individual(-6, 0, 0, 0), Parts.flat(Parts.side_color(Parts.coach_defends(coach.name))))
	p.art("assistants/" + coach.name.to_lower().replace(" ", "_").replace("-", "_"), photo.grow(-2))
	var words := Rect2(photo.end.x + 9, r.position.y + 2, r.end.x - photo.end.x - 15, r.size.y - 4)
	var middle := words.get_center().y
	Kit.text(p, Kit.BOLD, coach.name, words.position.x, middle - 11, 21, Color.WHITE, -1, words.size.x)
	p.tagged(coach.when, coach.line, Rect2(words.position.x, middle + 1, words.size.x, 20), -1, 1, 20)


static func _foot(p: Parts, at: Dictionary, view: Dictionary) -> void:
	var y: float = p.safe.end.y - at.foot - 6
	var x := p.safe.position.x
	var room: float = at.side.position.x - x - 48  # with even gaps up to START MATCH
	for one in [[0.38, "NEXT DAY", "%d AP" % view.next_day_price], [0.29, "PLAYBOOK", ""], [0.33, "DEPTH CHART", ""]]:
		p.wide_button(Rect2(x, y, one[0] * room, at.foot), one[1], one[2])
		x += one[0] * room + 16
	p.wide_button(Rect2(at.side.position.x, y, at.side.size.x, at.foot), "START MATCH", "", true)


# -- pointing at an offer (a phone's first tap) ----------------------------------------------


## The player's stats now and with it. Only what changes stands out.
static func upgrade_box(p: Parts, from: Rect2, now: Dictionary, then: Dictionary, offer: Dictionary) -> void:
	var defense: bool = offer.side == "defense"
	var area := Rect2(from.end.x + 22, clampf(from.position.y - 20, 0, p.safe.end.y - 330), 372, 226)
	p.panel(area, Parts.BOX, true)
	var photo := Rect2(area.position + Vector2(5, 3), Vector2(108, 78))
	p.draw_colored_polygon(p.slant(photo, 4), Parts.flat(Parts.side_color(defense)))
	p.bust(Parts.face_name(now.perk, defense), photo)
	var name := "%s %s" % [now.perk, now.position]
	p.stack([[name, p.lean, 26, Color.WHITE]], Rect2(photo.end.x + 12, photo.position.y, area.end.x - photo.end.x - 20, photo.size.y))
	var before := Parts.stats(now, defense, offer.family)
	var after := Parts.stats(then, defense, offer.family)
	for i in 3:
		var row := Rect2(area.position.x + 10, area.position.y + 88 + i * 45, area.size.x - 18, 40)
		var changed: bool = before[i][1] != after[i][1]
		var y := row.get_center().y
		if changed:
			p.poly(p.cut(row, 8), Parts.GOLD)
		Kit.text(p, Kit.BOLD, before[i][0], row.position.x + 14, y, 22, Parts.BLACK if changed else Color("aab4bd"))
		if changed:
			var wide := Kit.width(p.lean, after[i][1], 34)
			Kit.text(p, p.lean, after[i][1], row.end.x - 14, y, 34, Parts.BLACK, 1)
			p.right_arrow(Vector2(row.end.x - 14 - wide - 22, y), 18, Parts.BLACK)
			Kit.text(p, p.lean, before[i][1], row.end.x - 14 - wide - 44, y, 26, Parts.BLACK, 1)
		else:
			Kit.text(p, Kit.BOLD, before[i][1], row.end.x - 14, y, 22, Color("aab4bd"), 1)


## Who goes, who comes, both players' stats, and what is lost with him.
static func transfer_box(p: Parts, at: Dictionary, from: Rect2, offer: Dictionary, then: Dictionary) -> void:
	var defense: bool = offer.side == "defense"
	var old: Dictionary = offer.replaces
	var wide := 610.0
	var lines := range(2).map(func(i): return p.tagged(Perks.when(Perks.PERK, [old, then][i].perk), Perks.line(Perks.PERK, [old, then][i].perk), Rect2(0, 0, (wide - 30) / 2 - 6, 0), 0, 9, 21, false))
	var tall: float = 332.0 + 21 * lines.max()
	var area := Rect2(from.end.x + 22, clampf(from.get_center().y - tall / 2, at.body.position.y + 4, at.body.end.y - tall), wide, tall)
	p.panel(area, Parts.BOX, true)
	var half := (wide - 30) / 2
	for i in 2:
		var who: Dictionary = [old, then][i]
		var side := Rect2(area.position.x + 10 + i * (half + 12), area.position.y + 8, half, 100)
		var photo := Rect2(side.position, Vector2(104, 100))
		p.draw_colored_polygon(p.slant(photo, 4), Parts.flat([Parts.GRAY, Parts.side_color(defense)][i]))
		p.bust(Parts.face_name(who.perk, defense), photo)
		p.stack([[["GOES", "COMES"][i], Kit.BOLD, 21, [Parts.TIRED, Parts.BARS][i]], ["%s %s" % [who.perk, who.position], p.lean, 24, Color.WHITE]],
			Rect2(photo.end.x + 10, side.position.y, side.end.x - photo.end.x - 12, 100))
	var before := Parts.stats(old, defense, offer.family)
	var after := Parts.stats(then, defense, offer.family)
	for i in 3:
		var y := area.position.y + 132 + i * 38
		p.poly(p.cut(Rect2(area.position.x + 12, y - 17, wide - 18, 34), 8), Parts.WELL)
		Kit.text(p, Kit.BOLD, before[i][0], area.get_center().x + 3, y, 22, Parts.QUIET, 0)
		p.loud(before[i][1], area.position.x + 10 + half / 2, y, 27, Color.WHITE, 0, 0)
		var better := signi(after[i][3] - before[i][3])
		p.loud(after[i][1], area.position.x + 22 + half * 1.5, y, 27, Parts.BARS if better > 0 else Parts.TIRED if better < 0 else Color.WHITE, 0, 0)
	for i in 2:
		var who: Dictionary = [old, then][i]
		p.tagged(Perks.when(Perks.PERK, who.perk), Perks.line(Perks.PERK, who.perk), Rect2(area.position.x + 14 + i * (half + 12), area.position.y + 240, half - 6, 21 * lines.max()), 0)
	var lost: String = ", ".join(offer.loses.map(func(one): return one.line + (" X%d" % one.count if one.count > 1 else "")))
	var foot := Rect2(area.position.x + 10, area.end.y - 86, wide - 18, 78)
	p.poly(p.cut(foot, 9), Parts.BAD if lost else Parts.STEEL)
	p.stack([["UPGRADES LOST" if lost else "NO UPGRADES ARE LOST", p.lean, 23, Color.WHITE]] + ([[lost, Kit.BOLD, 22, Color.WHITE]] if lost else []), foot.grow(-6))
