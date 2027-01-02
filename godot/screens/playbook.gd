extends "res://screens/page.gd"
## PLAYBOOK: your deck by play, two cards side by side, your schemes, and your special cards in the top row, where the plays need no room. With an offer ({section, slot, offer}), it is where a card is picked for it. A column
## with more cards than fit scrolls by wheel, by two fingers, or by dragging it.

const Perks = preload("res://rules/perks.gd")
const HEAD := 46.0
const FOOT := 62.0
const PAD := 8.0
const GAP := 11.0
const WHEEL := 70.0
const FACE := 88.0  # the least a card has over its words
const DRAG := 10.0  # a press that moves farther than this scrolls, and picks nothing

var view := {}
var on := -1  # the id of the card that is picked
var piles := []  # a layer for each column's cards, which nothing shows outside of
var tall := [0.0, 0.0, 0.0, 0.0]  # a card's in each column: more where one says a lot, so his face still has room
var scrolled := [0.0, 0.0, 0.0, 0.0]
var grab := {}  # a column held down: {family, y, was, moved}


func _init() -> void:
	super()
	for family in 4:
		var pile := Parts.new(_paint_pile.bind(family))
		pile.clip_contents = true
		pile.name = "playbook %d" % family
		piles.append(pile)
		add_child(pile)


func look() -> void:
	view = host.run.shop.playbook(with.offer.kind) if with else host.run.playbook_view()
	for family in 4:
		tall[family] = view.plays[family].cards.reduce(func(most, one): return maxf(most, p.deck_foot(one, _wide(12)) + FACE), 174.0 if p.phone else 212.0)
		var room := _room(family)
		piles[family].position = room.position
		piles[family].fit_to(room.size, Rect2(Vector2.ZERO, room.size), p.phone)
		_scroll(family, 0)


func redraw() -> void:
	super()
	for pile in piles:
		pile.queue_redraw()


# -- where things are ------------------------------------------------------------------------


func _column(family: int) -> Rect2:
	var y := p.safe.position.y + p.top_tall() + 14
	var wide := (p.safe.size.x - 8 - 30) / 4
	return Rect2(p.safe.position.x + family * (wide + 10), y, wide, p.safe.end.y - 6 - y)


func _room(family: int) -> Rect2:
	var area := _column(family)
	return Rect2(area.position.x, area.position.y + HEAD, area.size.x, area.size.y - HEAD - (4.0 if with and not view.specials else FOOT + 10))


## A card's place in its column's own layer.
func _card(family: int, i: int) -> Rect2:
	var wide := _wide(12.0 if _most(family) > 0 else 0.0)
	return Rect2(PAD + i % 2 * (wide + GAP), PAD + i / 2 * (tall[family] + GAP) - scrolled[family], wide, tall[family])


func _wide(bar: float) -> float:
	return (_column(0).size.x - 2 * PAD - 6 - GAP - bar) / 2


func _long(family: int) -> float:
	return PAD + ceili(view.plays[family].cards.size() / 2.0) * (tall[family] + GAP)


func _most(family: int) -> float:
	return maxf(0, _long(family) - _room(family).size.y)


func _scroll(family: int, by: float) -> void:
	scrolled[family] = clampf(scrolled[family] + by, 0, _most(family))
	piles[family].queue_redraw()


func _cancel_rect() -> Rect2:
	return Rect2(p.safe.end.x - 540, p.safe.position.y, 200, p.top_tall())


func _use_rect() -> Rect2:
	return Rect2(p.safe.end.x - 326, p.safe.position.y, 318, p.top_tall())


## Your special cards: beside the title, or under all four plays while you pick one, where the schemes are not shown.
func _special_rect(i: int) -> Rect2:
	if with:
		var area := _column(0)
		var long: float = (_column(3).end.x - area.position.x - 2 * PAD) / view.specials.size()
		return Rect2(area.position.x + PAD + i * long, area.end.y - FOOT - 4, long - 8, FOOT)
	var left := p.safe.position.x + 26 + maxf(Kit.width(p.lean, _title()[0], 44), Kit.width(Kit.BOLD, _title()[1], 21))
	var wide := minf((p.back_rect().position.x - 20 - left) / view.specials.size(), 760.0)
	return Rect2(left + i * wide, p.safe.position.y, wide - 8, p.top_tall())


func _title() -> Array:
	if not with:
		return ["PLAYBOOK", "%d CARDS" % view.count]
	return [with.offer.kind, "PICK 1 OF YOUR %d CARDS%s" % [view.count, ": " + Perks.line(Perks.CARD_UPGRADE, "WINDOW") if with.offer.kind == "CARD UPGRADE" else ""]]


# -- pressing --------------------------------------------------------------------------------


func spots() -> Array:
	if not with:
		return [{id = ["close"], rect = p.back_rect()}]
	var made := [{id = ["close"], rect = _cancel_rect()}, {id = ["use"], rect = _use_rect()}]
	for family in 4:
		var room := _room(family)
		for i in view.plays[family].cards.size():
			var one: Dictionary = view.plays[family].cards[i]
			var r := _card(family, i)
			r.position += room.position
			if not one.why and r.intersection(room).size.y > 20:
				made.append({id = ["card", one.ids[0]], rect = r.intersection(room)})
	for i in view.specials.size():
		if not view.specials[i].why:
			made.append({id = ["card", view.specials[i].ids[0]], rect = _special_rect(i)})
	return made


func hear(event: InputEvent) -> void:
	var at: int = range(4).filter(func(family): return _room(family).has_point(event.position))[0] if "position" in event and range(4).any(func(family): return _room(family).has_point(event.position)) else -1
	if event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN] or event is InputEventPanGesture:
		if at >= 0:
			_scroll(at, event.delta.y * 14 if event is InputEventPanGesture else 0.0 if not event.pressed else WHEEL if event.button_index == MOUSE_BUTTON_WHEEL_DOWN else -WHEEL)
			_point()
		return
	if event is InputEventScreenTouch or event is InputEventMouseButton:
		grab = {family = at, y = event.position.y, was = scrolled[at], moved = false} if event.pressed and at >= 0 and _most(at) > 0 else {}
	elif grab and (event is InputEventScreenDrag or event is InputEventMouseMotion):
		grab.moved = grab.moved or absf(event.position.y - grab.y) > DRAG
		if grab.moved:
			held = []
			_scroll(grab.family, grab.was + grab.y - event.position.y - scrolled[grab.family])
			return
	super(event)


func press(id: Array) -> void:
	match id[0] if id else "":
		"card":
			on = id[1]
			redraw()
		"close": host.close()
		"use":
			if on >= 0 and not decide("buy", [with.section, with.slot, on]):
				host.close()


func escape() -> void:
	host.close()


# -- drawing ---------------------------------------------------------------------------------


func paint(p: Parts) -> void:
	p.turf()
	if with:
		var kind: String = with.offer.kind
		p.title.callv(_title())
		p.wide_button(_cancel_rect(), "CANCEL", "", false, false, "", state(["close"]))
		p.wide_button(_use_rect(), "REMOVE IT" if kind == "REMOVE ONE CARD" else "UPGRADE IT", "%d AP" % with.offer.price, true, on < 0, "", state(["use"]))
	else:
		p.back_row(_title()[0], _title()[1], state(["close"]))
	for family in 4:
		var play: Dictionary = view.plays[family]
		var area := _column(family)
		p.section(area)
		p.draw_colored_polygon(p.strip(area, 0, HEAD), Parts.RED)
		var y := area.position.y + HEAD / 2
		Kit.symbol(p, family, Vector2(area.position.x + 34, y), 30, Color.WHITE, Parts.RED.darkened(0.5))
		p.loud(play.name, area.position.x + 60, y, p.fit(play.name, 26, area.size.x - 116), Color.WHITE, -1, 6)
		p.loud("X%d" % play.cards.reduce(func(sum, one): return sum + one.count, 0), area.end.x - 6, y, 27, Parts.GOLD, 1, 6)
		if not with:
			_scheme(p, Rect2(area.position.x + PAD, area.end.y - FOOT - 6, area.size.x - 2 * PAD, FOOT), view.schemes[family])
	for i in view.specials.size():
		_special(p, _special_rect(i), view.specials[i])


## A special card, lying down: its picture, its name, how many, and what it does where there is room.
func _special(p: Parts, r: Rect2, one: Dictionary) -> void:
	var picked: bool = on in one.ids
	p.panel(r, Parts.GOLD if picked else Parts.FACE, picked or state(["card", one.ids[0]]) == 1)
	p.draw_colored_polygon(p.strip(r, 2, r.size.y - 2, 0.0, 64 / r.size.x), Parts.INK)
	p.special_mark(one.effect, Vector2(r.position.x + 36, r.get_center().y), r.size.y * 0.62)
	var x := r.position.x + 80
	var room := r.end.x - 14 - x
	var ink := Parts.BLACK if picked else Color.WHITE
	var y := r.position.y + r.size.y * 0.3
	var low := r.position.y + r.size.y * 0.72
	p.loud(one.effect, x, y, 25, ink, -1, 0)
	p.loud("X%d" % one.count, r.end.x - 10, y, 25, Parts.BLACK if picked else Parts.GOLD, 1, 0)
	var wide: bool = not one.why and not picked and room > 480
	if wide:
		p.tagged(one.when, one.line, Rect2(x, r.position.y + r.size.y * 0.7 - 10.5, room, 21), -1, 1)
	else:
		p.tight(Kit.BOLD, one.why if one.why else "PICKED" if picked else one.when, x, low, 20, Parts.TIRED if one.why else ink, room)


func _paint_pile(p: Parts, family: int) -> void:
	if not view:
		return
	var play: Dictionary = view.plays[family]
	for i in play.cards.size():
		var one: Dictionary = play.cards[i]
		var r := _card(family, i)
		if r.end.y > -10 and r.position.y < p.size.y + 10:
			p.deck_card(r, family, Parts.face_name(play.perk, false), one, on in one.ids, state(["card", one.ids[0]]) == 1)
	if _most(family) > 0:
		var track := Rect2(p.size.x - 15, PAD, 8, p.size.y - 2 * PAD)
		p.draw_rect(track.grow(2), Parts.BLACK)
		p.draw_rect(track, Parts.BAR)
		var part := p.size.y / _long(family)
		p.draw_rect(Rect2(track.position.x, track.position.y + track.size.y * (1 - part) * scrolled[family] / _most(family), track.size.x, track.size.y * part), Parts.GOLD)


static func _scheme(p: Parts, r: Rect2, scheme: Dictionary) -> void:
	p.poly(p.cut(r, 8), Parts.flat(Parts.BLUE), Color(1, 1, 1, 0.6), 2)
	Kit.shield(p, scheme.family, Vector2(r.position.x + 32, r.get_center().y), minf(46, r.size.y - 10), Parts.BLUE, Color.WHITE)
	var x := r.position.x + 64
	var words: String = "NO UPGRADES" if not scheme.count else scheme.line if scheme.count == 1 else "%s  X%d" % [scheme.line, scheme.count]
	p.stack([[scheme.name, Kit.BOLD, 21, Color.WHITE], [words, Kit.BOLD, 20, Parts.GOLD if scheme.count else Parts.QUIET]], Rect2(x, r.position.y, r.end.x - x - 6, r.size.y), -1, 0.9)
