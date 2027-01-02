extends RefCounted
## The playtest log: one file a run, "playtest/run-<number>.jsonl", with one line for each thing you decided, what you decided it from, and what
## came of it. It reads only what a screen may show, so the rival's scheme and its defenders' power can't be in it, nor a card's window or
## chances in your hand, which could give the scheme away. It never holds your team's name, a clock's time, or a place on the computer. If it
## can't be written, nothing happens.

const SafeFile = preload("res://saving/safe_file.gd")
const Season = preload("res://rules/season.gd")
const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const PLAY := ["kind", "side", "family", "yards", "result", "end", "matchup", "good", "distance", "called", "heads", "won"]  # of an event, and no more ("matchup" is a rival play against your scheme)

var on := true
var seconds := 0.0  # played, without pauses; game.gd counts them
var began := 0.0  # when this shop or match did
var number := -1


func _write(what: String, more := {}) -> void:
	if not on or number < 0:
		return
	var folder := SafeFile.path("playtest")
	DirAccess.make_dir_recursive_absolute(folder)
	var path := folder.path_join("run-%d.jsonl" % number)
	var file := FileAccess.open(path, FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE)
	if file:
		file.seek_end()
		file.store_line(JSON.stringify({what = what, at = snappedf(seconds, 0.1)}.merged(more), "", false))
		file.close()


## A run begins, or goes on.
func start(run, window: Array, goes_on := false) -> void:
	number = run.number
	seconds = 0
	began = 0
	_write("goes on" if goes_on else "run", {number = str(number), difficulty = run.difficulty, window = window}.merged(_when(run)))
	if run.phase == Season.Phase.SHOP:
		_write("offers", _offers(run.shop_view()))


func stop() -> void:
	if number >= 0:
		_write("left the run")
	number = -1


func quit_run() -> void:
	_write("quit the run")
	number = -1


static func _when(run) -> Dictionary:
	return {week = run.week, playoff_round = run.playoff_round}


static func _offers(view: Dictionary) -> Dictionary:
	var made := {week = view.week, day = view.day, ap = view.ap}
	for section in view.sections:
		made[section.to_lower()] = view.sections[section].offers.map(_named)
	return made


static func _named(offer: Dictionary) -> Dictionary:
	var made := {kind = offer.kind, name = offer.name, title = offer.title, price = offer.price}
	if offer.kind == "TRANSFER":
		made.player = {perk = offer.player.perk, power = offer.player.power, stamina = offer.player.stamina, chance = offer.player.chance}
	if offer.bought:
		made.bought = true
	return made


## What a decision is made from, to be written once it is made.
func before(run, what: String, with: Array) -> Dictionary:
	if not on or number < 0:
		return {}
	match what:
		"pick_heads": return {offered = run.heads_view().map(func(side): return side.map(func(one): return one.name)), picked = with}
		"draft":
			var view: Dictionary = run.draft_view()
			return {position = view.position, offered = view.choices.map(func(one): return {perk = one.perk, power = one.power, stamina = one.stamina, chance = one.chance}), picked = view.choices[with[0]].perk}
		"buy":
			var offers: Array = run.shop_view().sections[with[0]].offers
			return {bought = _named(offers[with[1]]) if with[1] < offers.size() else {}, section = with[0], card = with[2] if with.size() > 2 else -1}
		"sell", "unlock_slot": return {which = with[0]}
		"play":
			var hand: Array = run.game.hand()
			var scene: Dictionary = run.game.scene()
			return {down = scene.down, to_go = scene.to_go, spot = scene.spot, half = scene.half, clock = scene.clock, score = scene.score, hand = hand.map(_card),
				picked = _card((hand + run.game.ready_specials()).filter(func(one): return one.id == with[0])[0])}
		"choose_scheme": return {scheme = Rules.NAMES[with[0]] + " D"}
		"leave_shop": return {bye = run.shop.bye}
		"finish_match":
			var view: Dictionary = run.result_view()
			return {score = view.score, result = view.result, rival = view.rival.name, stats = view.stats}
		"call_toss", "choose_ball": return {chose = with[0]}
	return {}


func after(run, what: String, made: Dictionary, events: Array) -> void:
	if not on or number < 0 or what == "seen":
		return
	if events:
		made.events = events.map(_of)
	if what in ["buy", "sell", "unlock_slot", "next_day"]:
		made.ap_left = run.shop.ap
	if what in ["leave_shop", "finish_match"]:
		made.seconds = snappedf(seconds - began, 0.1)
		began = seconds
	_write(what, made)
	if run.phase == Season.Phase.SHOP and what in ["draft", "next_day", "unlock_slot", "leave_shop", "finish_match"]:
		_write("offers", _offers(run.shop_view()))
	if run.phase == Season.Phase.OVER:
		_write("the end", {ending = run.ending, record = run.record()}.merged(_when(run)))
		number = -1


static func _card(one: Dictionary) -> Array:
	return [Rules.NAMES[one.family] if Perks.is_play(one) else "", one.effect]


static func _of(event: Dictionary) -> Dictionary:
	var made := {}
	for one in PLAY:
		if event.has(one):
			made[one] = event[one]
	if made.get("family", -1) >= 0:
		made.family = Rules.NAMES[made.family]
	return made
