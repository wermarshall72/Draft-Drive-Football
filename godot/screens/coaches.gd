extends "res://screens/page.gd"
## COACH PICK: all six side by side, offense on the left and defense on the right. One a side, changed freely, until HIRE STAFF.

const GAP := 12.0

var sides := []  # the run's heads_view
var on := [-1, -1]  # who is picked on each side


func look() -> void:
	sides = host.run.heads_view()


func _areas() -> Array:
	var top_tall := 58.0 if p.phone else 66.0
	var y := p.safe.position.y + top_tall + 14
	var half := (p.safe.size.x - 8 - 14) / 2
	return range(2).map(func(side): return Rect2(p.safe.position.x + side * (half + 14), y, half, _foot().position.y - 14 - y))


func _foot() -> Rect2:
	var tall := 72.0 if p.phone else 64.0
	var half := (p.safe.size.x - 8 - 14) / 2
	return Rect2(p.safe.position.x + half + 14, p.safe.end.y - 6 - tall, half, tall)


func card_spots() -> Array:
	var made := []
	for side in 2:
		var area: Rect2 = _areas()[side]
		var wide := (area.size.x - 20 - 2 * GAP) / 3
		for i in 3:
			made.append({id = ["coach", side, i], rect = Rect2(area.position.x + 10 + i * (wide + GAP), area.position.y + 38, wide, area.size.y - 50)})
	return made


func spots() -> Array:
	return [pause_spot(), {id = ["hire"], rect = _foot()}]


func press(id: Array) -> void:
	if id and id[0] == "coach":
		on[id[1]] = id[2]
		redraw()
	elif id == ["hire"] and -1 not in on:
		decide("pick_heads", range(2).map(func(side): return sides[side][on[side]].name))


func paint(p: Parts) -> void:
	p.turf()
	p.top_row(58.0 if p.phone else 66.0, "HEAD COACHES", "PICK ONE FOR OFFENSE AND ONE FOR DEFENSE", 0, {}, "DRAFT", false, state(["pause"]))
	for side in 2:
		var area: Rect2 = _areas()[side]
		p.section(area)
		p.loud(["OFFENSE", "DEFENSE"][side], area.position.x + 20, area.position.y + 19, 28, Color.WHITE)
	_hire(p, _foot())


func paint_card(p: Parts, id: Array, r: Rect2, _hot: bool) -> void:
	_coach(p, r, sides[id[1]][id[2]], id[2] == on[id[1]])


static func _coach(p: Parts, r: Rect2, coach: Dictionary, on: bool) -> void:
	p.panel(r, Parts.WELL, on)
	var photo := r.size.y - 142
	p.coach_photo(p.strip(r, 2, photo), Rect2(r.position + Vector2(8, 10), Vector2(r.size.x - 10, photo - 10)), coach.name, on)
	p.name_band(r, photo - 6, 42, coach.name, Parts.LIT.darkened(0.25) if on else Parts.STEEL, 28)
	var tag := Kit.width(Kit.BOLD, coach.when, 21) + 16
	var middle := r.get_center().x + 1
	p.draw_rect(Rect2(middle - tag / 2, r.position.y + photo + 45, tag, 23), Parts.GOLD)
	Kit.text(p, Kit.BOLD, coach.when, middle, r.position.y + photo + 56.5, 21, Parts.BLACK, 0)
	p.stack([[coach.line, Kit.BOLD, 21, Color.WHITE]], Rect2(r.position.x + 8, r.position.y + photo + 71, r.size.x - 16, 64))
	if on:
		p.hired_chip(Rect2(r.get_center().x - 46, r.position.y + photo - 40, 92, 30))


## Who is picked, then the one main button, gray until there is one of each.
func _hire(p: Parts, r: Rect2) -> void:
	var names := range(2).map(func(side): return sides[side][on[side]].name if on[side] >= 0 else "")
	var both: bool = names[0] and names[1]
	p.wide_button(r, "HIRE STAFF", "", true, not both, "", state(["hire"]))
	var x := p.safe.position.x + 6
	for side in 2:
		var y := r.position.y + r.size.y * (0.27 + 0.46 * side)
		Kit.text(p, Kit.BOLD, ["OFFENSE", "DEFENSE"][side], x, y, 22, Parts.QUIET)
		p.loud(names[side] if names[side] else "NOT PICKED YET", x + 100, y, 25, Parts.GOLD if names[side] else Color("c3ccd4"), -1, 6)
