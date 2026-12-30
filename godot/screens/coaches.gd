extends RefCounted
## COACH PICK: all six side by side, offense on the left and defense on the right.

const Parts = preload("res://parts/screen_parts.gd")
const Kit = preload("res://parts/kit.gd")
const GAP := 12.0


## "moment" is {sides (the run's heads_view), on (the one picked on each side, or -1)}.
static func paint(p: Parts, moment: Dictionary) -> void:
	var s := p.safe
	var top := 58.0 if p.phone else 66.0
	var foot := 72.0 if p.phone else 64.0
	p.turf()
	p.top_row(top, "HEAD COACHES", "PICK ONE FOR OFFENSE AND ONE FOR DEFENSE", 0, {}, "DRAFT")
	var y := s.position.y + top + 14
	var half := (s.size.x - 8 - 14) / 2
	for side in 2:
		var area := Rect2(s.position.x + side * (half + 14), y, half, s.end.y - 6 - foot - 14 - y)
		p.section(area)
		p.loud(["OFFENSE", "DEFENSE"][side], area.position.x + 20, y + 19, 28, Color.WHITE)
		var wide := (half - 20 - 2 * GAP) / 3
		for i in 3:
			_coach(p, Rect2(area.position.x + 10 + i * (wide + GAP), y + 38, wide, area.size.y - 50), moment.sides[side][i], i == moment.on[side])
	_hire(p, moment, Rect2(s.position.x + half + 14, s.end.y - 6 - foot, half, foot))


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
static func _hire(p: Parts, moment: Dictionary, r: Rect2) -> void:
	var names := range(2).map(func(side): return moment.sides[side][moment.on[side]].name if moment.on[side] >= 0 else "")
	var both: bool = names[0] and names[1]
	p.wide_button(r, "HIRE STAFF", "", true, not both)
	var x := p.safe.position.x + 6
	for side in 2:
		var y := r.position.y + r.size.y * (0.27 + 0.46 * side)
		Kit.text(p, Kit.BOLD, ["OFFENSE", "DEFENSE"][side], x, y, 22, Parts.QUIET)
		p.loud(names[side] if names[side] else "NOT PICKED YET", x + 100, y, 25, Parts.GOLD if names[side] else Color("c3ccd4"), -1, 6)
