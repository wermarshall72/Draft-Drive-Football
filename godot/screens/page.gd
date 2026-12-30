extends Control
## What every screen of a run but the match is made of: a back, cards that can lift, and a top layer, with places to press that never move.
## A screen reads only the season's views (look), says what can be pressed (spots), and passes on what is chosen (press). game.gd is its host.

const Parts = preload("res://parts/screen_parts.gd")
const Kit = preload("res://parts/kit.gd")
const Rules = preload("res://rules/play_rules.gd")
const LIFT := 0.1  # seconds a card takes to rise or settle
const GUARD := 0.35  # after a choice, a second quick press can't choose the next thing

var host  # game.gd, or something with its run, decide, open, close, and pause
var with := {}  # what it was opened with
var p := Parts.new(paint)  # the back, which also knows the layout
var top := Parts.new(paint_top)
var cards := []  # {id, rect, layer, up (0 to 1), at (seconds of the last whole rise, or -1)}
var pointer := Vector2(-1, -1)
var touching := false
var held := []  # the spot the mouse or finger went down on
var over := []  # the spot the mouse is on
var clock := 0.0
var quiet := 0.0  # nothing can be pressed until this time


func _init() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	add_child(p)
	add_child(top)


func fit_to(whole: Vector2, area: Rect2, on_phone: bool) -> void:
	size = whole
	for layer in [p, top]:
		layer.fit_to(whole, area, on_phone)
	refresh()


## Something was decided, or the window changed: everything is read and drawn again.
func refresh() -> void:
	look()
	var all := card_spots()
	while cards.size() > all.size():
		cards.pop_back().layer.queue_free()
	for i in all.size():
		if i == cards.size():
			cards.append({up = 0.0, at = -1.0, id = [], layer = Parts.new()})
			add_child(cards[i].layer)
			move_child(top, -1)
		var card: Dictionary = cards[i]
		if card.id != all[i].id:
			card.up = 0.0
		card.merge(all[i], true)
		card.layer.paint = func(on): paint_card(on, card.id, card.rect, card.up > 0)
		card.layer.fit_to(size, p.safe, p.phone)
	_point()
	redraw()


func redraw() -> void:
	p.queue_redraw()
	top.queue_redraw()
	for card in cards:
		card.layer.queue_redraw()


# -- what a screen fills in ------------------------------------------------------------------


func look() -> void:  # read what is to be shown
	pass


func paint(_p: Parts) -> void:
	pass


func paint_top(_p: Parts) -> void:
	pass


func card_spots() -> Array:  # [{id, rect}, ...], each drawn by paint_card and a place to press
	return []


func paint_card(_p: Parts, _id: Array, _r: Rect2, _hot: bool) -> void:
	pass


func spots() -> Array:  # everything else to press: {id, rect, and maybe "first" (it wins over what is under it), "small" (no room for a thumb around it)}
	return []


func press(_id: Array) -> void:  # [] is a press on nothing
	pass


## This card is up, or on its way: usually the one pointed at.
func is_up(id: Array) -> bool:
	return id == over


## How far a card is moved now, from how far up it is.
func offset(card: Dictionary) -> Vector2:
	return Vector2(0, -5) * card.up


func tick(_delta: float) -> void:
	pass


## A movement this screen is showing ends at once.
func finish() -> void:
	pass


# -- pressing --------------------------------------------------------------------------------


func pause_spot() -> Dictionary:
	return {id = ["pause"], rect = Rect2(p.safe.end.x - 112, p.safe.position.y, 104, 58 if p.phone else 66)}


func spot_at(point: Vector2) -> Array:
	var all := spots() + cards
	var i := Kit.touched(all, point, p.phone)
	return all[i].id if i >= 0 else []


## 0, 1 while the mouse is on it, or 2 while it is held down.
func state(id: Array) -> int:
	return 2 if held == id and (over == id or touching) else 1 if over == id else 0


func _point() -> void:
	var now := [] if touching else spot_at(pointer)
	if now != over:
		over = now
		pointed()


func pointed() -> void:
	redraw()


func hear(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		pointer = event.position
		touching = false
		_point()
	elif event is InputEventScreenDrag and held:
		pointer = event.position
		var now := spot_at(pointer)
		if now and now[0] == held[0] and now != held:  # a thumb can slide along small rows to the one it wants
			held = now
			redraw()
	elif event is InputEventScreenTouch or event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		pointer = event.position
		touching = event is InputEventScreenTouch
		_point()
		var at := spot_at(pointer)
		if event.pressed:
			finish()
			held = at if at else ["nothing"]
			redraw()
			return
		var was := held
		held = []
		redraw()
		if clock < quiet or was != (at if at else ["nothing"]):
			return
		if at == ["pause"]:
			host.pause()
		else:
			press(at)
	elif event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_ESCAPE:
		escape()


func escape() -> void:
	host.pause()


## One decision: the host makes it, saves it, and shows what comes next. Returns why it couldn't be done, or "".
func decide(what: String, given := []) -> String:
	quiet = clock + GUARD
	return host.decide(what, given).why


func _process(delta: float) -> void:
	clock += delta
	tick(delta)
	for card in cards:
		var goal := 1.0 if is_up(card.id) else 0.0
		if card.up != goal:
			var was: float = card.up
			card.up = move_toward(was, goal, delta / LIFT)
			if (was > 0) != (card.up > 0):
				card.layer.queue_redraw()
		var to := offset(card)
		if card.layer.position != to:
			card.layer.position = to


## Every movement ends where it was going (for pictures).
func settle() -> void:
	finish()
	for i in 2:
		_process(1.0)
