extends Control
## The match on screen. It asks the rules (rules/match.gd) what is next, shows what happened, and passes on choices. Every
## picture comes from parts/parts.gd. What shows is always "shown", the scene after the last event that finished on screen: the
## rules play a rival's whole drive at once.

const Parts = preload("res://parts/parts.gd")
const Match = preload("res://rules/match.gd")
const Rules = preload("res://rules/play_rules.gd")
const Teams = preload("res://rules/teams.gd")
const P = Match.Phase
const NAME := "OWLS"
## Seconds the ball moves, then how long the result stays. A click or tap skips both.
const TIMES := {play = [0.45, 0.75], big = [0.8, 1.1], rival = [0.4, 0.55], kick = [0.75, 0.3], field_goal = [0.8, 0.9]}
const SETTLE := 0.2  # after a skip, a second quick click can't pick the next card

var game: RefCounted
var shown := {}
var mode := "panel"  # "panel": an answer is needed. "choose": a card or scheme. "act": something is playing
var cards := []  # the hand or schemes on show
var picked := -1
var played := -1  # the hand's place of the card being played
var queue := []  # events not finished on screen; the first is playing
var time := 0.0  # into the first event
var speed := 1.0
var panels := []  # results waiting for their button, the first on show
var plays := []  # the rival's drive so far, for its list
var drive_yards := 0
var scheme := 0  # yours, this drive
var book := false  # the playbook is open
var pointer := Vector2(-1, -1)
var touching := false
var held := ""  # the button the mouse or finger went down on
var chosen_at := 0.0
var clock := 0.0
var shake := 0.0
var bits := []  # paper in the air after a touchdown

var stage := Control.new()
var turf := Parts.new(func(p): p.turf())
var field := Parts.new(_paint_field)
var marks := Parts.new(_paint_marks)
var hand := []
var top := Parts.new(_paint_top)
var _slide := [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]  # each card's window as it is drawn
var _field_slide := []


func _init() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	add_child(turf)
	stage.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(stage)
	for layer in [field, marks]:
		stage.add_child(layer)
	for i in 4:
		var card := Parts.new(_paint_card.bind(i))
		card.pivot_offset = Parts.CARD / 2
		hand.append(card)
		stage.add_child(card)
	stage.add_child(top)


func fit_to(whole: Vector2, area: Rect2, on_phone: bool) -> void:
	size = whole
	for layer in [turf, field, marks, top] + hand:
		layer.fit_to(whole, area, on_phone)
	for i in 4:
		hand[i].size = Parts.CARD
	_place(true)


func start(number: int) -> void:
	game = Match.new(Teams.balanced(), Teams.rival(number), number)
	shown = game.scene()
	queue = []
	cards = []
	plays = []
	bits = []
	book = false
	var yours: bool = game.kicker == Match.RIVAL
	var who := 2 if yours else 0
	panels = [{shout = "KICKOFF!", title = "%s VS %s" % [NAME, game.rival.name], big = "YOUR BALL" if yours else "THEIR BALL", family = who,
		face = _face(who, not yours), labels = game.rival.labels,
		answers = [_answer("go", "LET'S GO", "THEY KICK OFF" if yours else "YOU KICK OFF")]}]
	mode = "panel"
	_redraw()


# -- what is on show -------------------------------------------------------------------------


func _teams() -> Array:
	var theirs := Color(game.rival.color)
	while theirs.get_luminance() > 0.45:  # white letters go on it
		theirs = theirs.darkened(0.08)
	return [[NAME, Parts.YOU], [game.rival.name, theirs]]


func _perk(family: int, defense: bool) -> String:
	var team: Dictionary = game._teams[0].team
	return (team.defense_perks if defense else team.offense_perks)[family]


func _face(family: int, defense: bool) -> String:
	return Parts.face_name(_perk(family, defense), defense)


func _player(family: int, defense: bool) -> String:
	return "%s %s" % [_perk(family, defense), (Rules.DEFENDERS if defense else Rules.LEADS)[family]]


static func _answer(id: String, words: String, small: String, gold := true) -> Dictionary:
	return {id = id, words = [words], small = small, gold = gold}


## From your own goal line, whoever has the ball.
static func yard(side: int, spot: int) -> float:
	return spot if side == Match.YOU else 100 - spot


static func place(side: int, spot: int) -> String:  # as you would say it
	if spot == 50:
		return "MIDFIELD"
	var yours := (spot < 50) == (side == Match.YOU)
	return "%s %d" % ["YOUR" if yours else "THEIR", mini(spot, 100 - spot)]


func _picking_defense() -> bool:
	return mode == "choose" and game.phase == P.SCHEME


## The rival's plays are running.
func _rival_drive() -> bool:
	return mode == "act" and queue[0].side == Match.RIVAL and queue[0].kind in ["play", "field_goal", "two", "punt_next"]


func buttons() -> Array:
	if book:
		return [{id = "book", rect = Rect2(top.safe.get_center().x + 340, top.safe.get_center().y - 188, 152, 48), words = ["CLOSE"], gold = true}]
	if mode == "panel":
		var made := []
		var answers: Array = panels[0].answers
		for i in answers.size():
			made.append(answers[i].merged({rect = top.answer_rect(i, answers.size())}))
		return made
	if _rival_drive():
		return [{id = "skip", rect = top.skip_rect(), words = ["SKIP"]}]
	if mode != "choose" or game.phase == P.SCHEME:
		return []
	var made := [{id = "book", rect = top.playbook_rect(), words = ["PLAYBOOK"]}]
	if game.phase == P.TWO:
		made.append({id = "kick_try", rect = top.side_rect(88, 0), words = ["KICK", "INSTEAD"], small = "+1"})
	if game.can_punt():
		made.append({id = "punt", rect = top.side_rect(50, 0), words = ["PUNT"]})
	if game.can_field_goal():
		made.append({id = "field_goal", rect = top.side_rect(88, 62 if game.can_punt() else 0), words = ["FIELD", "GOAL"], small = "%d%%" % game.field_goal().percent})
	return made


func card_at(point: Vector2) -> int:
	if mode == "choose" and not book:
		for i in 4:
			if top.card_rect(i).has_point(point):
				return i
	return -1


func button_at(point: Vector2) -> String:
	for one in buttons():
		if one.rect.grow(4).has_point(point):
			return one.id
	return ""


# -- painting --------------------------------------------------------------------------------


func _paint_field(p: Parts) -> void:
	if game == null:
		return
	var scene: Dictionary = shown
	var headline := "%s & %d" % [["1ST", "2ND", "3RD", "4TH"][scene.down - 1], scene.to_go]
	if scene.to_go + scene.spot == 100 and scene.to_go < 10:
		headline = headline.split("&")[0] + "& GOAL"
	var has_ball: int = scene.ball
	if mode == "act" and queue[0].kind in ["kickoff", "punt", "field_goal", "kick_try"]:
		headline = {kickoff = "KICKOFF", punt = "PUNT", field_goal = "FIELD GOAL", kick_try = "EXTRA POINT"}[queue[0].kind]
		has_ball = -1 if queue[0].kind == "kickoff" else has_ball
	elif mode == "panel" and panels[0].has("headline"):
		headline = panels[0].headline
		has_ball = panels[0].get("has_ball", -1)
	elif mode == "panel":
		headline = "KICKOFF"
		has_ball = -1
	elif mode == "choose" and game.phase == P.TWO or mode == "act" and queue[0].kind == "two":
		headline = "GO FOR 2"
	elif _picking_defense():
		headline = game.rival.name + " BALL"
	var when: String = "OVERTIME" if scene.half > 2 else "%s HALF  %d:%02d" % [["1ST", "2ND"][scene.half - 1], scene.clock / 60, scene.clock % 60]
	p.score(_teams(), scene.score, has_ball, headline, when)
	p.grass(_teams())


func _paint_marks(p: Parts) -> void:
	if game == null:
		return
	if mode == "act":
		_paint_act(p, queue[0], time)
	elif mode == "panel":
		var panel: Dictionary = panels[0]
		var area := p.field_rect().grow(-4)
		p.draw_rect(area, Color(0, 0, 0, 0.35))
		if panel.has("from"):
			p.field_line(panel.from, Parts.LINE)
			p.ball(panel.from, panel.to, 0.83)
		var age := clampf((clock - chosen_at) / 0.22, 0, 1)
		p.shout(panel.shout, panel.get("color", Parts.GOLD), 0.4, 0, 1.0 + 0.5 * (1 - age) ** 2)
	else:
		_paint_lines(p, shown)
		if _field_slide and game.phase != P.SCHEME:
			var past: bool = shown.spot + cards[picked].high >= 100 if picked >= 0 else false  # any of the end zone is a touchdown
			p.field_window(minf(shown.spot + _field_slide[0] - 0.5, 100), 120.0 if past else shown.spot + _field_slide[1] + 0.5)
			_paint_lines(p, shown)
		p.ball(yard(shown.ball, shown.spot), yard(shown.ball, shown.spot))
		if _picking_defense():
			p.question("WHAT WILL YOU STOP?", game.rival.name, game.rival.labels, yard(shown.ball, shown.spot))
	for bit in bits:
		p.draw_set_transform(bit.at, bit.turn)
		p.draw_rect(Rect2(-6, -4, 12, 8), bit.color)
	p.draw_set_transform(Vector2.ZERO)


func _paint_lines(p: Parts, scene: Dictionary) -> void:
	p.field_line(yard(scene.ball, scene.spot), Parts.LINE)
	if scene.spot + scene.to_go < 100:
		p.field_line(yard(scene.ball, scene.spot + scene.to_go), Color.WHITE, true)


## One event at "seconds" in: the ball goes where it really went, then the words say what happened.
func _paint_act(p: Parts, event: Dictionary, seconds: float) -> void:
	var times := _times(event)
	var part := clampf(seconds / times[0], 0, 1) if times[0] else 1.0
	var eased := 1 - (1 - part) ** 2
	var done := part >= 1
	var side: int = event.side
	var grow := 1.0 + 0.4 * maxf(0, 1 - (seconds - times[0]) / 0.18)
	var tall := 74
	match event.kind:
		"kickoff", "punt":
			var from := yard(side, 35 if event.kind == "kickoff" else event.before.spot)
			var to := yard(event.after.ball, event.after.spot)
			p.ball(lerpf(from, to, part), lerpf(from, to, part), 0.55, sin(part * PI) * 90, false)
		"field_goal", "kick_try":
			var from := yard(side, 85 if event.kind == "kick_try" else event.before.spot)
			var to := yard(side, 107 if event.good else 101)
			p.ball(lerpf(from, to, part), lerpf(from, to, part), 0.5 if event.good else lerpf(0.5, 0.2, part), sin(part * PI) * 80, false)
			if done:
				p.shout("IT'S GOOD!" if event.good else "NO GOOD!", _mood(event, event.good), 0.4, 90, grow)
		"play", "two":
			_paint_lines(p, event.before)
			var from := yard(side, event.before.spot)
			var to: float = from + event.yards * (1 if side == Match.YOU else -1)
			if event.result == "incompletion":  # up, and down where it started: it never looks like a gain
				p.ball(from, from, 0.5, sin(part * PI) * 60, false)
			else:
				var up := 0.0 if Rules.is_run(event.family) or event.result == "loss" else sin(part * PI) * 46
				p.ball(from, lerpf(from, to, eased), 0.5, up)
			if done and side == Match.YOU:
				p.shout(_words(event), _mood(event, event.yards > 0 or event.get("good", false)), 0.2 if tall < 80 else 0.4, tall, grow)


func _mood(event: Dictionary, good: bool) -> Color:
	return Parts.GOLD if good == (event.side == Match.YOU) else Color.WHITE


func _words(event: Dictionary) -> String:
	if event.kind == "two":
		return "2 POINTS!" if event.good else "NO GOOD!"
	match event.result:
		"turnover": return "FUMBLE!" if Rules.is_run(event.family) else "INTERCEPTED!"
		"incompletion": return "INCOMPLETION"
		"loss": return "%s: %d YARDS" % ["LOSS" if Rules.is_run(event.family) else "SACK", event.yards]
	if event.end == "touchdown":
		return "TOUCHDOWN!"
	var words := _gain(event.yards)
	if event.result == "big_play":
		return "BIG PLAY! " + words
	return "FIRST DOWN! " + words if event.has("first_down") else words


static func _gain(yards: int) -> String:
	return "NO GAIN" if yards == 0 else "%+d YARD%s" % [yards, "" if absi(yards) == 1 else "S"]


func _paint_card(p: Parts, index: int) -> void:
	if index >= cards.size():
		return
	var card: Dictionary = cards[index]
	if card.has("stops"):
		p.scheme_card(card, index == picked)
		return
	var look := {hot = index == picked or index == played, low = _slide[index][0], high = _slide[index][1]}
	if index == played and queue and queue[0].kind in ["play", "two"] and queue[0].result in ["gain", "big_play"]:
		var part := clampf(time / _times(queue[0])[0], 0, 1)
		look.landed = lerpf(Rules.PLAYS[card.family].low, queue[0].landed, 1 - (1 - part) ** 2)
	p.play_card(card, look)


func _paint_top(p: Parts) -> void:
	if game == null:
		return
	if mode == "panel":
		p.result(panels[0])
	elif _rival_drive():
		p.drive(_face(scheme, true), scheme, plays)
	elif mode == "choose" and picked >= 0 and game.phase != P.SCHEME:
		p.matrix(cards[picked], picked, shown.spot)
	if book:
		p.playbook()
	var over := button_at(pointer) if not touching or held else ""
	for one in buttons():
		p.button(one, one.id == over, one.id == held and one.id == over)


func _redraw() -> void:
	for layer in [field, marks, top] + hand:
		layer.queue_redraw()


# -- things that happen ----------------------------------------------------------------------


func _times(event: Dictionary) -> Array:
	match event.kind:
		"punt_next": return [0.0, 0.0]
		"kickoff", "punt": return TIMES.kick
		"field_goal": return TIMES.field_goal
		"kick_try": return [0.0, 0.0] if event.side == Match.RIVAL else [0.5, 0.5]
	if event.side == Match.RIVAL:
		return TIMES.rival
	return TIMES.big if event.result == "big_play" else TIMES.play


func _run(events: Array) -> void:
	queue = events
	time = 0
	mode = "act"
	picked = -1
	_begin()
	_redraw()


func _begin() -> void:  # an event starts to show
	var event: Dictionary = queue[0]
	shown = event.before
	field.queue_redraw()
	if event.side != Match.RIVAL or event.kind not in ["play", "two", "field_goal"]:
		return
	var row := {when = "%s & %d" % [["1ST", "2ND", "3RD", "4TH"][shown.down - 1], shown.to_go], family = event.get("family", -1), yards = "", label = "", good = true}
	row.name = "FIELD GOAL" if event.kind == "field_goal" else Rules.NAMES[event.family]
	if event.kind == "two":
		row.when = "FOR 2"
	plays.append(row)
	top.queue_redraw()


func _known(event: Dictionary) -> void:  # its ball has come down
	if event.side == Match.RIVAL and plays and event.kind in ["play", "two", "field_goal"]:
		var row: Dictionary = plays[-1]
		if event.kind == "field_goal":
			row.label = "GOOD" if event.good else "NO GOOD"
			row.good = not event.good
			row.yards = "%d" % event.distance
		else:
			row.yards = "%+d" % event.yards if event.yards else "0"
			row.merge(_verdict(event), true)
		top.queue_redraw()
	if event.end == "touchdown" and event.kind == "play" and event.side == Match.YOU:
		shake = 1.0
		_throw_paper()
	elif event.get("result", "") in ["turnover", "big_play"]:
		shake = 0.7


## How a rival play went against your scheme, in one label.
func _verdict(event: Dictionary) -> Dictionary:
	if event.kind == "two":
		return {label = "2 POINTS" if event.good else "NO GOOD", good = not event.good}
	match event.result:
		"turnover": return {label = "TURNOVER!", good = true}
		"incompletion": return {label = "INCOMPLETION", good = true}
		"loss": return {label = "LOSS" if Rules.is_run(event.family) else "SACK!", good = true}
	if event.end == "touchdown":
		return {label = "TOUCHDOWN", good = false}
	if event.result == "big_play":
		return {label = "BIG PLAY", good = false}
	return {label = {stopped = "STOPPED!", beaten = "BEAT YOU"}.get(event.matchup, ""), good = event.matchup == "stopped"}


func _process(delta: float) -> void:
	if game == null:
		return
	clock += delta
	if mode == "act" and not book:
		var before := time
		time += delta * speed
		var times := _times(queue[0])
		if before < times[0] and time >= times[0]:
			_known(queue[0])
		marks.queue_redraw()
		if played >= 0:
			hand[played].queue_redraw()
		if time >= times[0] + times[1]:
			_next()
	elif clock - chosen_at < 0.4:
		marks.queue_redraw()
	_place(false, delta)
	if shake > 0:
		shake = maxf(0, shake - delta * 3)
		stage.position = Vector2(randf_range(-1, 1), randf_range(-1, 1)) * 9 * shake ** 2
	if bits:
		for bit in bits:
			bit.speed.y += 900 * delta
			bit.at += bit.speed * delta
			bit.turn += delta * 7
		bits = bits.filter(func(bit): return bit.at.y < size.y)
		marks.queue_redraw()


func _next() -> void:
	var done: Dictionary = queue.pop_front()
	shown = done.after
	if done.side == Match.RIVAL and done.kind == "play":
		drive_yards += done.yards
	time = 0
	if queue:
		_begin()
	else:
		_settle(done)
	_redraw()


## Finish everything playing, at once.
func skip() -> void:
	while mode == "act":
		if time < _times(queue[0])[0]:
			_known(queue[0])
		_next()
	chosen_at = clock


## After the last event: a result to answer, the next kickoff, or the next choice.
func _settle(event: Dictionary) -> void:
	played = -1
	panels = _results(event)
	chosen_at = clock
	if panels:
		mode = "panel"
		cards = []
		if event.before.half != event.after.half and panels.size() > 1:  # the half ends after this panel
			shown = event.after.merged({half = event.before.half, clock = 0}, true)
	else:
		_go_on()


func _go_on() -> void:  # whatever the rules need next
	if game.phase == P.KICK:
		cards = []
		_run(game.kick())
		return
	if game.phase == P.OVER:
		start(randi())
		return
	mode = "choose"
	chosen_at = clock
	shown = game.scene()
	picked = -1
	var old := cards
	cards = game.schemes() if game.phase == P.SCHEME else game.hand()
	for i in 4:
		var stays: bool = old.size() == 4 and old[i].get("id", -1) == cards[i].get("id", -2)
		if not stays:  # dealt from below
			hand[i].position.y = size.y + 30 + i * 26
			hand[i].rotation = 0.12
			if cards[i].has("low"):
				_slide[i] = [float(cards[i].low), float(cards[i].high)]
	if not touching:
		_pick(card_at(pointer))
	_redraw()


## The panels an ending needs, first to last. None: play goes straight on.
func _results(event: Dictionary) -> Array:
	var made := []
	var end: String = event.end
	var yours: bool = event.side == Match.YOU
	var over: bool = game.phase == P.OVER
	if yours and event.kind == "play" and end in ["touchdown", "interception", "fumble", "downs"]:
		var card := {face = _face(event.family, false), family = event.family, title = _player(event.family, false), band = "play", headline = "%s BALL" % game.rival.name,
			has_ball = 1, from = yard(0, event.before.spot), to = yard(0, event.before.spot + event.yards), big = _gain(event.yards)}
		if end == "touchdown":
			card.merge({shout = "TOUCHDOWN!", perk = event.perk, perk_on = event.perk_on, headline = NAME + " SCORE", has_ball = 0, note = "BIG PLAY!" if event.result == "big_play" else "", loud_note = true,
				answers = [_answer("kick_try", "KICK", "+1, ALWAYS GOOD"), _answer("two", "GO FOR 2", "1 PLAY FROM THE 3", false)]}, true)
			card.to = 102
			if game.phase != P.TRY:
				card.answers = [_answer("go", "NEXT", "")]
		else:
			card.merge({shout = {interception = "INTERCEPTED!", fumble = "FUMBLE!", downs = "NOT ENOUGH!"}[end], color = Color.WHITE, answers = [_answer("go", "DEFEND", "")]}, true)
			if end == "downs":
				card.note = "YOU NEEDED %d ON 4TH DOWN" % event.before.to_go
			else:
				card.big = "THEIR BALL"
			if game.phase == P.SCHEME:
				card.answers[0].small = "FROM " + place(shown.ball, shown.spot)
		made.append(card)
	elif not yours and end and event.kind not in ["kickoff", "punt"]:
		made.append(_rival_ending(event))
	if over:
		var won: bool = game.score[0] > game.score[1]
		made.append({shout = "YOU WIN!" if won else "%s WIN" % game.rival.name, color = Parts.GOLD if won else Color.WHITE, title = "FINAL SCORE", face = _face(1 if won else 0, not won),
			family = 1 if won else 0, big = "%d TO %d" % game.score, note = "", headline = "FINAL", answers = [_answer("go", "PLAY AGAIN", "A NEW RIVAL")]})
	elif event.before.half != event.after.half:
		var you_kick: bool = game.kicker == Match.YOU
		made.append({shout = "HALFTIME" if event.after.half == 2 else "OVERTIME", title = "%s VS %s" % [NAME, game.rival.name], face = _face(3, false), family = 3,
			big = "%d TO %d" % game.score, headline = "HALFTIME" if event.after.half == 2 else "NEXT SCORE WINS",
			answers = [_answer("go", "KICK OFF" if you_kick else "TAKE BALL", "THEIR BALL FIRST" if you_kick else "THEY KICK OFF")]})
	return made


func _rival_ending(event: Dictionary) -> Dictionary:
	var last := event
	for one in game_events:
		if one.kind == "play":
			last = one
	var family: int = last.get("family", scheme)
	var stopped: bool = last.get("matchup", "") == "stopped"
	var end := event.end as String
	var card := {face = _face(family, true), family = family, title = _player(family, true), band = "scheme" if stopped else "play", headline = NAME + " BALL", has_ball = 0,
		from = yard(1, last.before.spot), to = yard(1, last.before.spot + last.get("yards", 0)), big = _gain(last.get("yards", 0)), perk = "", note = ""}
	var answer := _answer("go", "TAKE BALL", "THEY KICK OFF" if game.phase == P.KICK else "AT " + place(shown.ball, shown.spot))
	match end:
		"touchdown":
			card.merge({shout = game.rival.name + " SCORE", color = Color.WHITE, to = -2.0, headline = game.rival.name + " SCORE", has_ball = 1,
				note = "THE KICK IS GOOD: 7 POINTS" if event.kind == "kick_try" else "" if event.kind != "two" else "THEY WENT FOR 2: " + ("GOOD" if event.good else "NO GOOD")}, true)
		"field_goal":
			card.merge({shout = "FIELD GOAL", color = Color.WHITE, big = "3 POINTS", band = "", from = yard(1, event.before.spot), to = -2.0, headline = game.rival.name + " SCORE", has_ball = 1,
				note = "A %d-YARD KICK" % event.distance}, true)
		"missed_field_goal":
			card.merge({shout = "THEY MISSED!", big = "NO GOOD!", band = "", from = yard(1, event.before.spot), to = yard(1, event.before.spot), note = "A %d-YARD KICK" % event.distance}, true)
		"interception", "fumble":
			card.merge({shout = "INTERCEPTED!" if end == "interception" else "FUMBLE!", big = "YOUR BALL!", perk = _perk(family, true) if _perk(family, true) == "BALL HAWK" else "", perk_on = true}, true)
		"downs":
			card.merge({shout = "STOPPED!", big = "ONLY " + _gain(last.yards).trim_prefix("+") if last.yards > 0 else _gain(last.yards), note = "THEY NEEDED %d ON 4TH DOWN" % last.before.to_go}, true)
		"punt":
			card.merge({shout = "THEY PUNT!", band = "scheme", family = scheme, face = _face(scheme, true), title = _player(scheme, true), big = "%s THIS DRIVE" % _gain(drive_yards),
				note = "4TH & %d AT %s" % [event.before.to_go, place(1, event.before.spot)], from = yard(1, event.before.spot), to = yard(1, event.before.spot)}, true)
			answer.small = "AFTER THE PUNT"
		"half", "game":
			card.merge({shout = "TIME'S UP!", big = _gain(last.get("yards", 0)), headline = "END OF HALF" if event.before.half < 3 else "OVERTIME", has_ball = 1}, true)
	if game.phase == P.OVER or event.before.half != event.after.half:
		answer = _answer("go", "NEXT", "")
	card.answers = [answer]
	return card


var game_events := []  # the rival's whole drive, to look back at when it ends


# -- choices ---------------------------------------------------------------------------------


func press(id: String) -> void:
	match id:
		"book":
			book = not book
		"skip":
			skip()
		"go":
			panels.pop_front()
			shown = game.scene()
			chosen_at = clock
			if panels.is_empty():
				_go_on()
		"kick_try":
			panels = []
			cards = []
			_run(game.kick_try())
		"two":
			panels = []
			game.go_for_two()
			_go_on()
		"punt":
			cards = []
			_run(game.punt())
		"field_goal":
			cards = []
			_run(game.kick_field_goal())
	_redraw()


func play(index: int) -> void:
	if game.phase == P.SCHEME:
		scheme = cards[index].family
		plays = []
		drive_yards = 0
		cards = []
		game_events = game.choose_scheme(scheme)
		_run(game_events.duplicate())
		return
	played = index
	_run(game.play(cards[index].id))


func _pick(index: int) -> void:
	if index == picked:
		return
	picked = index
	_field_slide = [] if index < 0 or not cards[index].has("low") else _field_slide if _field_slide else [float(cards[index].low), float(cards[index].high)]
	_redraw()


# -- mouse and touch -------------------------------------------------------------------------


## Mouse: pointing shows details, a click plays. Touch: the first tap shows details, the second plays.
func hear(event: InputEvent) -> void:
	if game == null:
		return
	if event is InputEventMouseMotion:
		var was := button_at(pointer)
		pointer = event.position
		touching = false
		_pick(card_at(pointer))
		if was != button_at(pointer):
			top.queue_redraw()
	elif event is InputEventScreenTouch or (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT):
		touching = event is InputEventScreenTouch
		pointer = event.position
		if event.pressed:
			_down()
		else:
			_up()
	elif event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE and book:
		press("book")


func _down() -> void:
	held = button_at(pointer)
	if held:
		top.queue_redraw()
	elif mode == "act" and not _rival_drive():
		skip()
	elif book:
		press("book")
	elif clock - chosen_at >= SETTLE:
		held = "card %d" % card_at(pointer)


func _up() -> void:
	var was := held
	held = ""
	var card := card_at(pointer)
	if was == "card %d" % card and mode == "choose":
		if card >= 0 and (picked == card or not touching):
			play(card)
		elif touching:
			_pick(card)
	elif was and was == button_at(pointer):
		press(was)
	top.queue_redraw()


# -- movement --------------------------------------------------------------------------------


## Cards lift, lean toward the pointer, and settle; windows slide to where they belong.
func _place(at_once: bool, delta := 0.0) -> void:
	var near := 1.0 if at_once else 1.0 - exp(-16.0 * delta)
	for i in 4:
		var card: Parts = hand[i]
		var home: Rect2 = top.card_rect(i)
		var goal := home.position
		var turn := 0.0
		var big := 1.0
		card.visible = cards.size() == 4 and (mode == "choose" or played >= 0)
		card.z_index = 1 if i in [picked, played] else 0
		if i == played:
			goal.y -= 20
			big = 1.03
		elif played >= 0:
			goal.y += 16
		elif i == picked:
			goal.y -= 12
			if not touching:
				turn = clampf((pointer.x - home.get_center().x) / home.size.x, -0.5, 0.5) * 0.04
		card.modulate = card.modulate.lerp(Color(0.45, 0.45, 0.5) if played >= 0 and i != played else Color.WHITE, near)
		card.position = card.position.lerp(goal, near)
		card.rotation = lerpf(card.rotation, turn, near)
		card.scale = card.scale.lerp(Vector2.ONE * big, near)
		if cards.size() == 4 and cards[i].has("low"):
			if _slid(_slide[i], cards[i], near):
				card.queue_redraw()
			if i == picked and _field_slide and _slid(_field_slide, cards[i], near):
				marks.queue_redraw()
	top.z_index = 2


func _slid(slide: Array, card: Dictionary, near: float) -> bool:
	if slide == [float(card.low), float(card.high)]:
		return false
	for i in 2:
		var goal: float = [card.low, card.high][i]
		slide[i] = lerpf(slide[i], goal, near) if absf(slide[i] - goal) > 0.02 else goal
	return true


## Finish every movement at once (for pictures).
func settle() -> void:
	_place(true)
	chosen_at = clock - 1
	_redraw()


func _throw_paper() -> void:
	bits = []
	for i in 70:
		bits.append({at = Vector2(size.x * randf(), field.field_rect().position.y - randf_range(0, 60)), speed = Vector2(randf_range(-160, 160), randf_range(-380, 60)), turn = randf() * TAU,
			color = [Parts.GOLD, Parts.YOU.lightened(0.3), Color.WHITE][i % 3]})
