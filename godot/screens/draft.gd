extends RefCounted
## DRAFT: your two coaches along the top, your eight positions down the left, and three players to pick from.

const Parts = preload("res://parts/screen_parts.gd")
const Kit = preload("res://parts/kit.gd")
const Rules = preload("res://rules/play_rules.gd")
const LIST := 250.0
const GAP := 14.0


## "moment" is {view (the run's draft_view), heads (its two coaches: {name, when, line}), on (who is highlighted), and maybe pointed (which of
## your players is looked at)}.
static func paint(p: Parts, moment: Dictionary) -> void:
	var view: Dictionary = moment.view
	var s := p.safe
	var top := 58.0 if p.phone else 66.0
	var foot := 72.0 if p.phone else 64.0
	p.turf()
	p.top_row(top, "DRAFT YOUR " + view.position, "PICK %d OF 8" % view.number, 0, {}, "DRAFT")
	var y := s.position.y + top + 12
	var tall := 48.0 if p.phone else 56.0
	var half := (s.size.x - 8 - GAP) / 2
	for i in 2:
		_head(p, Rect2(s.position.x + i * (half + GAP), y, half, tall), moment.heads[i])
	y += tall + 14
	var pointed: int = moment.get("pointed", -1)
	var list := Rect2(s.position.x, y, LIST, s.end.y - 6 - y)
	_list(p, list, view, pointed)
	var area := Rect2(s.position.x + LIST + GAP, y, s.end.x - 8 - s.position.x - LIST - GAP, s.end.y - 6 - foot - GAP - y)
	var wide := (area.size.x - 2 * GAP) / 3
	for i in 3:
		player(p, Rect2(area.position.x + i * (wide + GAP), y, wide, area.size.y), view.choices[i], view, i == moment.on)
	p.wide_button(Rect2(area.position.x, area.end.y + GAP, area.size.x, foot), "DRAFT %s %s" % [view.choices[moment.on].perk, view.position], "", true)
	if pointed >= 0:  # his whole card, beside his row
		var who: Dictionary = view.team[pointed]
		p.poly(p.slant(Rect2(area.position, Vector2(area.size.x, area.size.y)), 8), Color(0.05, 0.07, 0.08, 0.32))
		var card := Rect2(area.position.x + 26, y, wide, area.size.y)
		var row := list.position.y + (pointed + 0.5) * (list.size.y + 6) / 8 - 3
		p.draw_colored_polygon(PackedVector2Array([Vector2(list.end.x + 6, row), Vector2(card.position.x + 6, row - 16), Vector2(card.position.x + 6, row + 16)]), Parts.GOLD)
		player(p, card, who.merged({when = Parts.Perks.when(Parts.Perks.PERK, who.perk), line = Parts.Perks.line(Parts.Perks.PERK, who.perk)}), who, true)


## A coach you hired: his face, name, and one line, so the picks can be built around him.
static func _head(p: Parts, r: Rect2, coach: Dictionary) -> void:
	p.panel(r)
	p.coach_head(Rect2(r.position + Vector2(9, 3), Vector2(r.size.y - 2, r.size.y - 6)), coach.name)
	var x := r.position.x + r.size.y + 18
	p.loud(coach.name, x, r.get_center().y, 25, Parts.GOLD, -1, 0)
	x += Kit.width(p.lean, coach.name, 25) + 16
	p.tagged(coach.when, coach.line, Rect2(x, r.get_center().y - 11, r.end.x - x - 6, 22), -1, 1, 22)


static func _list(p: Parts, area: Rect2, view: Dictionary, pointed: int) -> void:
	var step := (area.size.y + 6) / 8
	for i in 8:
		var r := Rect2(area.position.x, area.position.y + i * step, area.size.x, step - 6)
		if i >= view.team.size():
			p.empty_position(r, (Rules.LEADS + Rules.DEFENDERS)[i], i == view.team.size())
			continue
		var who: Dictionary = view.team[i]
		p.poly(p.slant(r, 5), Parts.TILE_GRAY, Parts.GOLD if i == pointed else Color(1, 1, 1, 0.6), 4 if i == pointed else 2)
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
	p.panel(r, Parts.BOX, hot)
	var stats := 36.0 if p.phone else 42.0
	var photo := r.size.y - 3 * stats - 72
	p.big_player(r, photo, who, about, hot)
	var color := Parts.side_color(about.side == "defense")
	p.name_band(r, photo - 24, 42, "%s %s" % [who.perk, about.position], color if hot else Parts.faded(color))
	p.one_or_two(who.when, who.line, Rect2(r.position.x + 12, r.position.y + photo + 20, r.size.x - 22, r.size.y - 3 * stats - 8 - photo - 21))
	var all := Parts.stats(who, about.side == "defense", about.family)
	for i in 3:
		p.stat(Rect2(r.position.x + 10 + 2 - i, r.end.y - 7 - (3 - i) * stats, r.size.x - 18, stats - 4), all[i])
