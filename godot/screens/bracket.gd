extends "res://screens/page.gd"
## PLAYOFFS: the bracket before each round's shop. Your next game has a gold edge, and the winners go on to the right.

const Season = preload("res://rules/season.gd")
const FAINT := Color("8d97a0")
const WIRE := Color("8d9aa5")

var season := {}  # the run's season_view


func look() -> void:
	season = host.run.season_view()


func _next() -> Rect2:
	return Rect2(p.safe.end.x - 8 - 540, p.safe.end.y - 78, 540, 72)


func spots() -> Array:
	return [pause_spot(), {id = ["next"], rect = _next()}]


func press(id: Array) -> void:
	if id == ["next"]:
		decide("seen")


func paint(p: Parts) -> void:
	p.turf()
	p.top_row(p.top_tall(), "PLAYOFFS", "LOSE AND YOU ARE OUT", Parts.stop(season), season, season.round_name, false, state(["pause"]))
	var s := p.safe
	var y := s.position.y + p.top_tall() + 14
	var area := Rect2(s.position.x, y, s.size.x - 8, _next().position.y - 14 - y)
	p.panel(area)
	var wide := (area.size.x - 40) / 3.72
	var gap := (area.size.x - 40 - 3 * wide - wide * 0.62) / 3
	var tall := minf(84, (area.size.y - 48) / 4 - 10)
	var before := []
	for i in Season.ROUNDS.size():
		var x := area.position.x + 18 + i * (wide + gap)
		p.loud(Season.ROUNDS[i], x + 6, y + 22, 25, Parts.GOLD if season.playoff_round == i + 1 else Color.WHITE)
		var step := (area.size.y - 48) / (4 >> i)
		var games: Array = season.bracket[i] if i < season.bracket.size() else []
		var here := []
		for at in 4 >> i:
			var r := Rect2(x, y + 42 + (at + 0.5) * step - tall / 2, wide, tall)
			here.append(r)
			for from in before.slice(at * 2, at * 2 + 2):
				var bend := r.position.x - gap / 2
				p.draw_polyline(PackedVector2Array([Vector2(from.end.x + 3, from.get_center().y), Vector2(bend, from.get_center().y), Vector2(bend, r.get_center().y), Vector2(r.position.x, r.get_center().y)]), WIRE, 4)
			_game(p, r, games[at] if at < games.size() else [], i + 1 == season.playoff_round)
		before = here
	var cup := Vector2(area.end.x - wide * 0.31 - 8, before[0].get_center().y)
	p.draw_line(Vector2(before[0].end.x + 3, cup.y), Vector2(cup.x - 70, cup.y), WIRE, 4)
	p.trophy(cup - Vector2(0, 14), 150)
	Kit.text(p, p.lean, "CHAMPION", cup.x, cup.y + 88, 24, Parts.GOLD, 0)
	p.wide_button(_next(), "GO TO THE %s SHOP" % season.round_name, "", true, false, "", state(["next"]))


## Two teams, or neither yet. "now": it is this round's.
static func _game(p: Parts, r: Rect2, game: Array, now: bool) -> void:
	if now and game.any(func(one): return one.you):
		p.poly(p.cut(r.grow(6), 9), Parts.GOLD)
	p.poly(p.cut(r, 8), Parts.WELL, Color(1, 1, 1, 0.6), 2)
	var played := game.any(func(one): return one.won)
	for k in 2:
		var line := Rect2(r.position.x + 3, r.position.y + 3 + k * (r.size.y - 6) / 2, r.size.x - 6, (r.size.y - 6) / 2)
		var y := line.get_center().y
		if not game:
			Kit.text(p, Kit.BOLD, "TO BE PLAYED", line.get_center().x, y, 20, FAINT, 0)
			continue
		var one: Dictionary = game[k]
		var out: bool = played and not one.won
		if one.you:
			p.draw_rect(line, Color(one.color).darkened(0.25))
		p.helmet(Rect2(line.position + Vector2(34, 2), Vector2(44, line.size.y - 4)), Color(one.color).lerp(Parts.WELL, 0.6 if out else 0.0))
		Kit.text(p, p.lean, str(one.seed), line.position.x + 19, y, 23, FAINT if out else Parts.GOLD, 0)
		p.squeeze(Kit.BOLD, one.name, line.position.x + 84 + (r.size.x - 130) / 2, y, 22, FAINT if out else Color.WHITE, r.size.x - 134)
		if one.won:
			p.poly(p.cut(Rect2(line.end.x - 36, y - 11, 30, 22), 5), Parts.GOOD)
			Kit.text(p, Kit.BOLD, "W", line.end.x - 21, y, 20, Color.WHITE, 0)
