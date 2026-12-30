extends "res://screens/page.gd"
## The match RESULT: who won, both teams' stats, the season so far, and the way on to the next shop. Also a Bye Week, without a score.

const Season = preload("res://rules/season.gd")
const GAP := 14.0
const SIDE := 540.0
const FOOT := 72.0
const WON := Color("14753a")
const LOST := Color("b0231f")

var view := {}  # the run's result_view


func look() -> void:
	view = host.run.result_view()


func _next() -> Rect2:
	return Rect2(p.safe.end.x - 8 - SIDE, p.safe.end.y - 6 - FOOT, SIDE, FOOT)


func spots() -> Array:
	return [pause_spot(), {id = ["next"], rect = _next()}]


func press(id: Array) -> void:
	if id == ["next"]:
		decide("seen" if view.result == "BYE" else "finish_match")


## Where the button goes, in its words.
static func onward(next: Dictionary) -> String:
	if next.ending:
		return "NEXT"
	return "GO TO THE %s" % next.round_name if next.playoff_round else "GO TO WEEK %d SHOP" % next.week


func paint(p: Parts) -> void:
	var s := p.safe
	var season: Dictionary = view.season
	var top := 58.0 if p.phone else 66.0
	var tall := 108.0 if p.phone else 136.0
	p.turf()
	var week := season.round_name if season.playoff_round else "WEEK %d" % season.week as String
	p.top_row(top, week if season.playoff_round else "%s  %s" % [week, "BYE" if view.result == "BYE" else "FINAL"], "PLAYOFFS, FINAL SCORE" if season.playoff_round else "REGULAR SEASON", Parts.stop(season), season, week, true, state(["pause"]))
	var y := s.position.y + top + GAP - 2
	if view.result == "BYE":
		_bye(p, Rect2(s.position.x, y, s.size.x - 8, tall))
	else:
		_score(p, Rect2(s.position.x, y, s.size.x - 8, tall), view)
	y += tall + GAP
	var right := _next().position.x
	var left := Rect2(s.position.x, y, right - GAP - s.position.x, s.end.y - 6 - y)
	var box := Rect2(right, y, SIDE, s.end.y - 6 - FOOT - GAP - y)
	if view.result == "BYE":  # no stats, so the season has the room
		box = Rect2(s.position.x, y, s.size.x - 8, box.size.y)
	else:
		_stats(p, left, view)
	if season.playoff_round:
		_rounds(p, box, season)
	else:
		_season(p, box, season)
	p.wide_button(_next(), onward(view.next), "", true, false, "", state(["next"]))


## Your three playoff games, first to last: who it is, and how it ended.
static func _rounds(p: Parts, r: Rect2, season: Dictionary) -> void:
	p.panel(r)
	p.loud("PLAYOFFS", r.position.x + 24, r.position.y + 24, 28, Parts.GOLD, -1, 0)
	Kit.text(p, Kit.BOLD, "LOSE AND YOU ARE OUT", r.end.x - 14, r.position.y + 24, 21, Parts.QUIET, 1)
	var played: Array = season.history.filter(func(one): return one.playoff_round > 0)
	var top := r.position.y + 48
	var tall := (r.end.y - 8 - top) / 3
	for i in 3:
		var row := Rect2(r.position.x + 12, top + i * tall, r.size.x - 20, tall - 8)
		var game: Dictionary = played[i] if i < played.size() else {}
		if i == played.size() - 1:
			p.poly(p.cut(row.grow(3), 9), Parts.GOLD)
		p.poly(p.cut(row, 8), {"WIN": WON, "LOSS": LOST}[game.result] if game else Color(Parts.WELL, 0.7))
		var y := row.get_center().y
		var ink := Color.WHITE if game else Color("8d97a0")
		Kit.text(p, Kit.BOLD, Season.ROUNDS[i], row.position.x + 14, y, 22, ink)
		if game:
			p.loud(game.rival, row.get_center().x + 40, y, p.fit(game.rival, 26, 190), ink, 0, 5)
			p.loud("%s %d-%d" % [game.result[0], game.score[0], game.score[1]], row.end.x - 12, y, 28, ink, 1, 5)


## In the scoreboard's place: nobody played.
static func _bye(p: Parts, r: Rect2) -> void:
	p.panel(r)
	var tall := r.size.y - 22
	p.art("assistants/bye_week", Rect2(r.position + Vector2(24, 11), Vector2(tall * 1.2, tall)))
	p.loud("BYE WEEK", r.get_center().x + 4, r.get_center().y - 16, 72 if p.phone else 84, Parts.GOLD, 0, 14)
	Kit.text(p, Kit.BOLD, "NO MATCH THIS WEEK", r.get_center().x + 4, r.end.y - 26, 24, Color.WHITE, 0)


## The scoreboard: a helmet, name, and score on each side, and how it ended between them.
static func _score(p: Parts, r: Rect2, moment: Dictionary) -> void:
	p.panel(r)
	var middle := r.get_center() + Vector2(4, 0)
	var y := middle.y
	var plate := Rect2(middle.x - 132, r.position.y + 14, 264, r.size.y - 28)
	p.poly(p.slant(Rect2(plate.position + Vector2(4, 6), plate.size), 12), Parts.BLACK)
	p.poly(p.slant(plate, 12), Parts.GOLD if moment.result == "WIN" else LOST, Color.WHITE, 3)
	Kit.text(p, p.lean, "WIN" if moment.result == "WIN" else "LOSS", plate.get_center().x + 6, y, 74 if p.phone else 82, Parts.BLACK if moment.result == "WIN" else Color.WHITE, 0, plate.size.x)
	var wide := 132.0 if p.phone else 150.0
	for side in 2:
		var way := -1.0 if side == 0 else 1.0
		var team: Dictionary = moment.season if side == 0 else moment.rival
		var color := Color(team.color)
		var edge := r.position.x + 20 if side == 0 else r.end.x - 12
		p.draw_set_transform(Vector2(edge, 0), 0, Vector2(-way, 1))  # theirs faces yours
		p.helmet(Rect2(0, r.position.y + 6, wide, r.size.y - 18), color)
		p.draw_set_transform(Vector2.ZERO)
		var number := str(moment.score[side])
		var score := middle.x + way * 208
		p.loud(number, score, y, 84 if p.phone else 96, Color.WHITE if (moment.result == "WIN") == (side == 0) else Color("aab4bd"), 0, 14)
		var from := edge - way * (wide + 10)
		var to := score + way * 68
		p.loud(team.name, (from + to) / 2, y, p.fit(team.name, 40, absf(to - from) - 20), Color.WHITE, 0, 10)
		var line := Rect2(minf(edge, middle.x + way * 160), r.end.y - 11, absf(middle.x + way * 160 - edge), 6)
		p.draw_rect(line, color)


## Bars grow out from the middle, the longer of each two full.
static func _stats(p: Parts, r: Rect2, moment: Dictionary) -> void:
	p.panel(r)
	var middle := r.get_center().x + 4
	p.loud("TEAM STATS", middle, r.position.y + 24, 28, Parts.GOLD, 0, 0)
	var colors := [Color(moment.season.color), Color(moment.rival.color)]
	for side in 2:
		var name: String = moment.season.name if side == 0 else moment.rival.name
		Kit.text(p, p.lean, name, r.position.x + 24 if side == 0 else r.end.x - 14, r.position.y + 24, p.fit(name, 24, r.size.x / 2 - 128), Color.WHITE, -1 if side == 0 else 1)
	var top := r.position.y + 46
	var step: float = (r.end.y - 6 - top) / moment.stats.size()
	for i in moment.stats.size():
		var one: Array = moment.stats[i]
		var row := Rect2(r.position.x + 12, top + i * step, r.size.x - 20, step - 6)
		p.poly(p.cut(row, 8), Parts.WELL)
		var y := row.get_center().y
		Kit.text(p, Kit.BOLD, one[0], middle, y, 22, Color.WHITE, 0, 150)
		for side in 2:
			var way := -1.0 if side == 0 else 1.0
			var most := row.size.x / 2 - 84 - 74
			var long: float = most * maxi(0, one[1 + side]) / maxf(1, maxf(one[1], one[2]))
			var bar := Rect2(middle + way * 84 - (most if side == 0 else 0.0), y - 11, most, 22)
			p.draw_rect(bar.grow(2), Parts.BLACK)
			p.draw_rect(bar, Color("0f1215"))
			if long:
				p.draw_rect(Rect2(bar.end.x - long if side == 0 else bar.position.x, bar.position.y, long, bar.size.y), colors[side])
				p.draw_rect(Rect2(bar.end.x - long if side == 0 else bar.position.x, bar.position.y, long, bar.size.y), Color.WHITE, false, 2)
			var better: bool = one[2 - side] >= one[1 + side] if one[0] == "TURNOVERS" else one[1 + side] >= one[2 - side]
			Kit.text(p, p.lean, str(one[1 + side]), middle + way * (84 + most + 38), y, 27, Color.WHITE if better else Color("aab4bd"), 0)


## Ten tiles, five a row, and how many losses are left.
static func _season(p: Parts, r: Rect2, season: Dictionary) -> void:
	p.panel(r)
	p.loud("SEASON", r.position.x + 24, r.position.y + 24, 28, Parts.GOLD, -1, 0)
	p.loud("%d-%d" % season.record, r.end.x - 14, r.position.y + 24, 34, Color.WHITE, 1, 0)
	var top := r.position.y + 46
	var gap := 7.0
	var tall := (r.end.y - 50 - top) / 2
	var wide := (r.size.x - 22 - 4 * gap) / 5
	var last: int = season.week - 1
	for i in season.weeks:
		if i != last:
			_week(p, Rect2(r.position.x + 12 + i % 5 * (wide + gap), top + i / 5 * tall, wide, tall - gap), i + 1, season.history[i] if i < season.history.size() else {}, false)
	_week(p, Rect2(r.position.x + 12 + last % 5 * (wide + gap), top + last / 5 * tall, wide, tall - gap), last + 1, season.history[last], true)
	var y := r.end.y - 25
	Kit.text(p, Kit.BOLD, "LOSSES", r.position.x + 22, y, 22, Color.WHITE)
	for i in Season.LOSSES:
		var box := Rect2(r.position.x + 98 + i * 46, y - 17, 40, 34)
		var lost: bool = i < season.record[1]
		p.poly(p.cut(box, 7), LOST if lost else Parts.WELL, Color.WHITE if lost else Parts.GRAY, 2)
		if lost:
			for way in [-1, 1]:
				p.draw_line(box.get_center() + Vector2(-9, -9 * way), box.get_center() + Vector2(9, 9 * way), Color.WHITE, 6)
	Kit.text(p, Kit.BOLD, "%d LOSSES AND YOU ARE FIRED" % Season.LOSSES, r.end.x - 16, y, 21, Parts.QUIET, 1, 260)


## Green for a win and red for a loss, under a bar in that team's color. The one just played stands out of its row with a gold edge.
static func _week(p: Parts, r: Rect2, number: int, played: Dictionary, latest: bool) -> void:
	if not played:
		p.poly(p.cut(r, 8), Color(Parts.WELL, 0.7))
		Kit.text(p, Kit.BOLD, "WEEK", r.get_center().x, r.get_center().y - 11, 20, Color("8d97a0"), 0)
		Kit.text(p, p.lean, str(number), r.get_center().x, r.get_center().y + 13, 24, Color("8d97a0"), 0)
		return
	if latest:
		p.poly(p.cut(r.grow(6), 9), Parts.BLACK)
		p.poly(p.cut(r.grow(4), 9), Parts.GOLD)
	p.poly(p.cut(r, 8), {"WIN": WON, "LOSS": LOST, "BYE": Parts.TEAL.darkened(0.2)}[played.result])
	var middle := r.get_center().x
	if played.result == "BYE":
		p.loud("BYE", middle, r.get_center().y, 27, Color.WHITE, 0, 0)
		return
	var bar := Rect2(r.position + Vector2(8, 0), Vector2(r.size.x - 8, 11))
	p.draw_rect(bar.grow_individual(0, 0, 0, 3), Parts.BLACK)
	p.draw_rect(bar, Color(played.color))
	var words: Array = Array(played.rival.split(" "))
	var room := r.size.y - 14 - 38
	var each := 19.0
	for i in words.size():
		p.squeeze(Kit.BOLD, words[i], middle, r.position.y + 15 + room / 2 + (i - (words.size() - 1) / 2.0) * each, 20, Color.WHITE, r.size.x - 8)
	p.loud("%s %d-%d" % [played.result[0], played.score[0], played.score[1]], middle, r.end.y - 21, p.fit("%s %d-%d" % [played.result[0], played.score[0], played.score[1]], 25, r.size.x - 8), Color.WHITE, 0, 5)
