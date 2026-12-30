extends "res://screens/page.gd"
## The SHOP. An offer is drawn by offer.gd. Pointing shows an offer's details; a press selects it, and its BUY button buys it. Selling a coach
## and unlocking a slot take the same two steps.

const Perks = preload("res://rules/perks.gd")
const Items = preload("res://rules/shop_items.gd")
const Offer = preload("res://screens/offer.gd")
const SECTIONS := ["TEAM", "PLAYBOOK"]
const BUTTON := 60.0  # BUY's height, in a box
## The old shop's movements, in seconds. Each offer rises in turn, whatever it is; the one selected keeps still.
const BALL := {every = 8.0, flight = 1.1, spin = 0.44}
const RISE := {first = 3.0, every = 6.0, long = 0.42, high = 6.0, across = 0.13 / 220, down = 0.13 / 173}
const OPENING := {long = 2.0, blink = 0.12, colored = 0.24, moves = [0.6, 1.05], helmet = [1.1, 1.5], name = [1.5, 1.75]}

var view := {}  # the run's shop_view
var at := {}  # where everything is
var chosen := []  # the offer, locked slot, or coach that is selected
var chosen_at := 0.0
var after := {}  # the player an offer changes, as he would be with it
var opening := INF  # seconds since a new week's shop opened. A run that goes on starts with everything in place
var open_for := 0.0
var ball := Parts.new(func(on): Kit.football(on, Vector2.ZERO, 40))
var strip := Parts.new(_paint_strip)


func _init() -> void:
	super()
	add_child(ball)
	add_child(strip)
	ball.visible = false


func fit_to(whole: Vector2, area: Rect2, on_phone: bool) -> void:
	strip.fit_to(whole, area, on_phone)
	super(whole, area, on_phone)


func look() -> void:
	view = host.run.shop_view()
	at = places(p)
	if chosen and not _still_there():
		chosen = []
	after = _after(_shown())


func redraw() -> void:
	super()
	strip.queue_redraw()


## {body, top, foot (heights), TEAM, PLAYBOOK, side, offer (its size)}. A phone's buttons are 72 tall: 44 points.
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


# -- pressing --------------------------------------------------------------------------------


func card_spots() -> Array:
	var made := []
	for section in SECTIONS:
		var shown: Dictionary = view.sections[section]
		for slot in shown.offers.size() + shown.locked.size():
			made.append({id = ["offer" if slot < shown.offers.size() else "locked", section, slot], rect = slot_rect(at, section, slot)})
	return made


func _foot_rects() -> Dictionary:
	var y: float = p.safe.end.y - at.foot - 6
	var x := p.safe.position.x
	var room: float = at.side.position.x - x - 48  # with even gaps up to START MATCH
	var made := {start = Rect2(at.side.position.x, y, at.side.size.x, at.foot)}
	for one in [[0.38, "day"], [0.29, "playbook"], [0.33, "depth"]]:
		made[one[1]] = Rect2(x, y, one[0] * room, at.foot)
		x += one[0] * room + 16
	return made


func spots() -> Array:
	var made := [pause_spot()]
	var feet := _foot_rects()
	for id in feet:
		made.append({id = [str(id)], rect = feet[id]})
	for i in view.coaches.size():
		made.append({id = ["coach", i], rect = _coach_rect(i)})
	if not chosen:
		return made
	if chosen[0] == "coach":
		return made + [{id = ["sell"], rect = _sell_rect(chosen[1]), first = true}]
	var box := _box()
	return made + [{id = ["box"], rect = box, first = true}] if _reason() else [{id = ["go"], rect = _go_rect(box), first = true}, {id = ["box"], rect = box, first = true}] + made


func press(id: Array) -> void:
	var kind: String = id[0] if id else ""
	if kind in ["go", "sell"] and clock - chosen_at < GUARD:  # it has only just appeared
		return
	match kind:
		"offer", "locked", "coach":
			var bought: bool = kind == "offer" and view.sections[id[1]].offers[id[2]].bought
			_choose([] if bought or id == chosen and not touching else id)
		"box": pass
		"go":
			var was := chosen
			if was[0] == "locked":
				decide("unlock_slot", [was[1]])
			elif _offer().picks_a_card:
				var offer := _offer()
				_choose([])
				host.open("pick", {section = was[1], slot = was[2], offer = offer})
			else:
				decide("buy", [was[1], was[2]])
		"sell": decide("sell", [view.coaches[chosen[1]].name])
		"day": decide("next_day")
		"start": decide("leave_shop")
		"playbook", "depth": host.open(kind)
		_: _choose([])


## A decision unselects: what was selected is bought, sold, or gone.
func decide(what: String, given := []) -> String:
	chosen = []
	return super(what, given)


func _still_there() -> bool:
	if chosen[0] == "coach":
		return chosen[1] < view.coaches.size()
	var offers: Array = view.sections[chosen[1]].offers
	return chosen[2] >= offers.size() if chosen[0] == "locked" else not offers[chosen[2]].bought


func _choose(id: Array) -> void:
	chosen = id
	chosen_at = clock
	pointed()


func pointed() -> void:
	after = _after(_shown())
	redraw()


## What the box is about: what is selected, else what the mouse is on. [] when that is nothing with details.
func _shown() -> Array:
	var id := chosen if chosen else over
	if not id or id[0] not in ["offer", "locked"] or id[0] == "locked" and not chosen:
		return []
	return id if id[0] == "locked" or id[2] < view.sections[id[1]].offers.size() and not view.sections[id[1]].offers[id[2]].bought else []


func _after(id: Array) -> Dictionary:
	return host.run.shop.player_after(id[1], id[2]) if id and id[0] == "offer" else {}


func _offer() -> Dictionary:
	var id := _shown()
	return view.sections[id[1]].offers[id[2]] if id and id[0] == "offer" else {}


## Why what is shown can't be had, in the rules' own words, or "".
func _reason() -> String:
	var id := _shown()
	return "" if not id else view.sections[id[1]].unlock_why if id[0] == "locked" else _offer().why


func is_up(id: Array) -> bool:
	return id == _shown()


# -- drawing ---------------------------------------------------------------------------------


func paint(p: Parts) -> void:
	p.turf()
	p.title("SHOP", "%s, DAY %d" % [view.season.round_name if view.playoffs else "WEEK %d" % view.week, view.day])
	p.pause_button(at.top, state(["pause"]))
	var ap := _ap_rect()
	p.panel(ap)
	var wide := Kit.width(p.lean, str(view.ap), 40) + 34
	p.loud(str(view.ap), ap.get_center().x + 3 - wide / 2, ap.get_center().y, 40, Parts.GOLD, -1, 0)
	Kit.text(p, Kit.BOLD, "AP", ap.get_center().x + 5 + wide / 2, ap.get_center().y + 6, 23, Parts.GOLD, 1)
	for section in SECTIONS:
		p.section(at[section])
		var first := slot_rect(at, section, 0)
		if section == "TEAM":
			var tab := Rect2(first.position.x + 6, first.position.y - 27, first.size.x - 6, 28)
			p.poly(p.slant(tab, 5), Parts.PLUM, Color.WHITE, 3)
			Kit.text(p, Kit.BOLD, "ASSISTANT COACH", tab.get_center().x + 2, tab.get_center().y - 1, 21, Color.WHITE, 0, tab.size.x)
		p.loud(section, slot_rect(at, section, 1 if section == "TEAM" else 0).position.x + 8, first.position.y - 14, 24)
	_right(p, at.side)
	var feet := _foot_rects()
	p.wide_button(feet.day, "NEXT DAY", "%d AP" % view.next_day_price, false, view.next_day_why != "", "", state(["day"]))
	p.wide_button(feet.playbook, "PLAYBOOK", "", false, false, "", state(["playbook"]))
	p.wide_button(feet.depth, "DEPTH CHART", "", false, false, "", state(["depth"]))
	p.wide_button(feet.start, "START MATCH" if not view.bye else "SKIP TO WEEK %d" % (view.week + 1) if view.week < view.season.weeks else "SKIP TO PLAYOFFS", "", true, false, "", state(["start"]))


func paint_card(p: Parts, id: Array, r: Rect2, hot: bool) -> void:
	var shown: Dictionary = view.sections[id[1]]
	if id[0] == "locked":
		var i: int = id[2] - shown.offers.size()
		p.locked_slot(r, id[2] + 1, shown.locked[i], i == 0 and not shown.unlock_why)
	else:
		Offer.paint(p, r, shown.offers[id[2]], _face(shown.offers[id[2]]), hot)


func paint_top(p: Parts) -> void:
	if view.unlocked and opening < OPENING.long:
		var words := "%s ITEMS UNLOCKED!" % view.unlocked as String
		var wide := Kit.width(p.lean, words, 40) + 60
		var note := Rect2(at.TEAM.end.x + 5 - wide / 2, at.body.get_center().y - 36, wide, 72)
		p.panel(note, Parts.RARITY[view.unlocked], true)
		Kit.text(p, p.lean, words, note.get_center().x + 3, note.get_center().y, 40, Parts.BLACK, 0, wide)
	var id := _shown()
	if not id:
		return
	var box := _box()
	if id[0] == "locked":
		simple_box(p, box, "UNLOCK SLOT %d" % (view.sections[id[1]].offers.size() + 1), [["ONE MORE %s OFFER EVERY DAY" % id[1], Color.WHITE]], "")
	elif _offer().kind == "UPGRADE":
		upgrade_box(p, box, _player(_offer()), after if after else _player(_offer()), _offer())
	elif _offer().kind == "TRANSFER":
		transfer_box(p, box, _offer(), after if after else _offer().replaces, chosen or _reason())
	else:
		var words := [[_offer().line if _offer().line else "PLAIN CARD", Color.WHITE]]
		if _offer().kind == "NEW PLAY" and _offer().name:
			words.push_front([_offer().name, Parts.GOLD])
		simple_box(p, box, "%s UPGRADE" % _offer().title if _offer().kind == "SCHEME" else _offer().title if _offer().kind == "ASSISTANT" else Offer.kind(_offer()), words, _offer().when)
	var go := _go_rect(box)
	if _reason():
		p.poly(p.cut(go, 9), Parts.FLAG)
		Kit.text(p, p.lean, _reason(), go.get_center().x, go.get_center().y, p.fit(_reason(), 26, go.size.x - 14), Color.WHITE, 0, go.size.x)
	elif chosen:
		var cost: int = view.sections[id[1]].unlock_price if id[0] == "locked" else _offer().price
		p.wide_button(go, "UNLOCK" if id[0] == "locked" else "PICK A CARD" if _offer().picks_a_card else "BUY", "%d AP" % cost, true, false, "", state(["go"]))


func _player(offer: Dictionary) -> Dictionary:
	return view.players.filter(func(one): return one.side == offer.side and one.family == offer.family)[0]


func _face(offer: Dictionary) -> String:
	if offer.kind == "UPGRADE":
		return Parts.face_name(_player(offer).perk, offer.side == "defense")
	return Parts.face_name(offer.player.perk, offer.side == "defense") if offer.kind == "TRANSFER" else ""


func _ap_rect() -> Rect2:
	return Rect2(p.safe.end.x - 112 - 142, p.safe.position.y, 126, at.top)


## The season so far, and who is next. These are what moves when a new week opens.
func _paint_strip(p: Parts) -> void:
	var t := opening
	var part := func(span: Array): return clampf((t - span[0]) / (span[1] - span[0]), 0, 1)
	var rival := Rect2(_ap_rect().position.x - 16 - 372, p.safe.position.y, 372, at.top)
	var season: Dictionary = view.season
	var moving := {}
	if t < OPENING.moves[1]:
		moving = {was = Parts.stop(season) - 1, part = 1 - (1 - part.call(OPENING.moves)) ** 3, lit = t >= OPENING.colored or t >= OPENING.blink and t < OPENING.blink * 1.5}
	if view.bye:
		p.panel(rival, Parts.TEAL)
		Kit.text(p, p.lean, "BYE WEEK", rival.get_center().x + 4, rival.get_center().y - 12, 30, Color.WHITE, 0)
		Kit.text(p, Kit.BOLD, "NO MATCH THIS WEEK", rival.get_center().x + 4, rival.get_center().y + 16, 21, Color.WHITE, 0)
	else:
		p.rival_box(rival, view.rival, 372 * (1 - part.call(OPENING.helmet)) ** 2, ceili(part.call(OPENING.name) * view.rival.name.length()))
	var left := p.safe.position.x + 168
	p.season_strip(Rect2(left, p.safe.position.y, rival.position.x - 14 - left, at.top), season, moving)


func _coach_rect(i: int) -> Rect2:
	var area: Rect2 = at.side
	var y := area.position.y + 30 + 2 * (56 if p.phone else 68) + 12 + 27
	var row: float = (area.end.y - 4 - y) / view.most_coaches
	return Rect2(area.position.x + 12, y + i * row, area.size.x - 24, row - 5)


## In his own row, so nobody else's line is covered.
func _sell_rect(i: int) -> Rect2:
	var row := _coach_rect(i)
	return Rect2(row.end.x - (146 if p.phone else 130), row.position.y + (1 if p.phone else 0), 140 if p.phone else 124, row.size.y - (3 if p.phone else 2))


func _right(p: Parts, area: Rect2) -> void:
	p.section(area)
	var x := area.position.x + 12
	p.loud("YOUR PLAYERS", x + 6, area.position.y + 15, 24)
	Kit.text(p, Kit.BOLD, "POWER", area.end.x - 10, area.position.y + 15, 20, Parts.QUIET, 1)
	var tile := Vector2((area.size.x - 24 - 18) / 4, 56 if p.phone else 68)
	for i in 8:
		p.player_tile(Rect2(Vector2(x + i % 4 * (tile.x + 6), area.position.y + 30 + i / 4 * (tile.y + 6)), tile), view.players[i])
	var y := _coach_rect(0).position.y - 27
	p.loud("YOUR COACHES", x + 4, y + 13, 24)
	Kit.text(p, Kit.BOLD, "%d OF %d" % [view.coaches.size(), view.most_coaches], area.end.x - 12, y + 13, 21, Parts.QUIET, 1)
	for i in view.most_coaches:
		coach_row(p, _coach_rect(i), view.coaches[i] if i < view.coaches.size() else {}, chosen == ["coach", i] or over == ["coach", i])
	if chosen and chosen[0] == "coach":
		var sell := _sell_rect(chosen[1])
		var words := "+%d AP" % view.coaches[chosen[1]].sell
		p.panel(sell, Parts.BAD.lightened(0.15) if state(["sell"]) else Parts.BAD)
		if p.phone:
			Kit.text(p, p.lean, "SELL", sell.position.x + 14, sell.get_center().y, 23, Color.WHITE)
			Kit.text(p, Kit.BOLD, words, sell.end.x - 4, sell.get_center().y, 21, Parts.GOLD, 1)
		else:
			Kit.text(p, p.lean, "SELL", sell.get_center().x + 3, sell.get_center().y - 12, 27, Color.WHITE, 0)
			Kit.text(p, p.lean, words, sell.get_center().x + 3, sell.get_center().y + 15, 22, Parts.GOLD, 0)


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
	p.art(Parts.assistant_art(coach.name), photo.grow(-2))
	var words := Rect2(photo.end.x + 9, r.position.y + 2, r.end.x - photo.end.x - 15, r.size.y - 4)
	var middle := words.get_center().y
	Kit.text(p, Kit.BOLD, coach.name, words.position.x, middle - 11, 21, Color.WHITE, -1, words.size.x)
	p.tagged(coach.when, coach.line, Rect2(words.position.x, middle + 1, words.size.x, 20), -1, 1, 20)


# -- what is pointed at or selected ----------------------------------------------------------


func _box() -> Rect2:
	var id := _shown()
	var from := slot_rect(at, id[1], id[2])
	var offer := _offer()
	var more := BUTTON + 8 if chosen or _reason() else 0.0
	if offer and offer.kind == "TRANSFER":
		var tall := 332.0 + 21 * _transfer_lines(offer)
		return Rect2(from.end.x + 22, clampf(from.get_center().y - tall / 2, at.body.position.y + 4, at.body.end.y - tall), TRANSFER, tall)
	var size_ := Vector2(372, 226 + more) if offer and offer.kind == "UPGRADE" else Vector2(340, 126 + more)
	return Rect2(from.end.x + 22, clampf(from.position.y - 20, 0, p.safe.end.y - 104 - size_.y), size_.x, size_.y)


func _go_rect(box: Rect2) -> Rect2:
	if _offer() and _offer().kind == "TRANSFER":
		return Rect2(box.end.x - 218, box.end.y - 84, 206, 72)
	return Rect2(box.position.x + 10, box.end.y - BUTTON - 10, box.size.x - 18, BUTTON)


## A name and what it does: [[words, color], ...], or one line after its trigger.
static func simple_box(p: Parts, area: Rect2, name: String, lines: Array, when: String) -> void:
	p.panel(area, Parts.FACE, true)
	Kit.text(p, p.lean, name, area.position.x + 16, area.position.y + 24, p.fit(name, 28, area.size.x - 28), Parts.GOLD)
	var words := Rect2(area.position.x + 14, area.position.y + 48, area.size.x - 26, 70)
	if when:
		p.tagged(when, lines[0][0], words)
	else:
		p.stack(lines.map(func(one): return [one[0], Kit.BOLD, 22, one[1]]), words)


## The player's stats now and with it. Only what changes stands out.
static func upgrade_box(p: Parts, area: Rect2, now: Dictionary, then: Dictionary, offer: Dictionary) -> void:
	var defense: bool = offer.side == "defense"
	p.panel(area, Parts.FACE, true)
	var photo := Rect2(area.position + Vector2(5, 3), Vector2(108, 78))
	p.draw_colored_polygon(p.slant(photo, 4), Parts.flat(Parts.side_color(defense)))
	p.bust(Parts.face_name(now.perk, defense), photo)
	var name := "%s %s" % [now.perk, now.position]
	p.stack([[name, p.lean, 26, Color.WHITE]], Rect2(photo.end.x + 12, photo.position.y, area.end.x - photo.end.x - 20, photo.size.y))
	var before: Array = now.stats
	var after: Array = then.stats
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


const TRANSFER := 610.0


func _transfer_lines(offer: Dictionary) -> int:
	return [offer.replaces, offer.player].map(func(who): return p.tagged(Perks.when(Perks.PERK, who.perk), Perks.line(Perks.PERK, who.perk), Rect2(0, 0, (TRANSFER - 30) / 2 - 6, 0), 0, 9, 21, false)).max()


## Who goes, who comes, both players' stats, and what is lost with him. "shares" leaves room for a button at the foot.
static func transfer_box(p: Parts, area: Rect2, offer: Dictionary, then: Dictionary, shares: bool) -> void:
	var defense: bool = offer.side == "defense"
	var old: Dictionary = offer.replaces
	var wide := area.size.x
	p.panel(area, Parts.FACE, true)
	var half := (wide - 30) / 2
	for i in 2:
		var who: Dictionary = [old, then][i]
		var side := Rect2(area.position.x + 10 + i * (half + 12), area.position.y + 8, half, 100)
		var photo := Rect2(side.position, Vector2(104, 100))
		p.draw_colored_polygon(p.slant(photo, 4), Parts.flat([Parts.GRAY, Parts.side_color(defense)][i]))
		p.bust(Parts.face_name(who.perk, defense), photo)
		p.stack([[["GOES", "COMES"][i], Kit.BOLD, 21, [Parts.TIRED, Parts.BARS][i]], ["%s %s" % [who.perk, who.position], p.lean, 24, Color.WHITE]],
			Rect2(photo.end.x + 10, side.position.y, side.end.x - photo.end.x - 12, 100))
	var before: Array = old.stats
	var after: Array = then.stats
	for i in 3:
		var y := area.position.y + 132 + i * 38
		p.poly(p.cut(Rect2(area.position.x + 12, y - 17, wide - 18, 34), 8), Parts.WELL)
		Kit.text(p, Kit.BOLD, before[i][0], area.get_center().x + 3, y, 22, Parts.QUIET, 0)
		p.loud(before[i][1], area.position.x + 10 + half / 2, y, 27, Color.WHITE, 0, 0)
		var better := signi(after[i][3] - before[i][3])
		p.loud(after[i][1], area.position.x + 22 + half * 1.5, y, 27, Parts.BARS if better > 0 else Parts.TIRED if better < 0 else Color.WHITE, 0, 0)
	for i in 2:
		var who: Dictionary = [old, then][i]
		p.tagged(Perks.when(Perks.PERK, who.perk), Perks.line(Perks.PERK, who.perk), Rect2(area.position.x + 14 + i * (half + 12), area.position.y + 240, half - 6, area.size.y - 332), 0)
	var lost: String = ", ".join(offer.loses.map(func(one): return one.line + (" X%d" % one.count if one.count > 1 else "")))
	var foot := Rect2(area.position.x + 10, area.end.y - 86, wide - (240 if shares else 18), 78)
	p.poly(p.cut(foot, 9), Parts.BAD if lost else Parts.STEEL)
	p.stack([["UPGRADES LOST" if lost else "NO UPGRADES ARE LOST", p.lean, 23, Color.WHITE]] + ([[lost, Kit.BOLD, 22, Color.WHITE]] if lost else []), foot.grow(-6))


# -- movement --------------------------------------------------------------------------------


func offset(card: Dictionary) -> Vector2:
	if card.id[0] == "locked":
		return Vector2(0, -_rise(card.rect))
	return (1 - card.up) * Vector2(2, 4) if card.up > 0 else Vector2(0, -_rise(card.rect))


## Now and then every offer rises a little and settles, one after the other across the shop.
func _rise(r: Rect2) -> float:
	var since := open_for - RISE.first
	if since < 0:
		return 0.0
	var from: Vector2 = r.position - at.TEAM.position
	var t := fmod(since, RISE.every) - from.x * RISE.across - from.y * RISE.down
	return RISE.high * sin(PI * t / RISE.long) if t > 0 and t < RISE.long else 0.0


func tick(delta: float) -> void:
	open_for += delta
	if opening < OPENING.long:
		opening += delta
		strip.queue_redraw()
		if opening >= OPENING.long:
			top.queue_redraw()
	var t := fmod(open_for, BALL.every) - (BALL.every - BALL.flight)
	ball.visible = t > 0
	if t > 0:  # across the sign, and behind the season's box
		ball.position = Vector2(lerpf(-40, p.safe.position.x + 210, t / BALL.flight), p.safe.position.y + 34 - 26 * sin(PI * t / BALL.flight))
		ball.rotation = TAU * t / BALL.spin


## A new week: everything new comes in.
func begin() -> void:
	opening = 0.0


func finish() -> void:
	if opening < OPENING.long:
		opening = INF
		strip.queue_redraw()
		top.queue_redraw()
