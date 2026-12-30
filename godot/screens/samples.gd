extends RefCounted
## The moments the pictures show. Each is a real run (rules/season.gd) moved to that week; a screen gets only what the run's views hand it.
## A match doesn't count team stats yet, so RESULT's are made up here, and add up.

const Season = preload("res://rules/season.gd")
const Teams = preload("res://rules/teams.gd")
const Shop = preload("res://rules/shop.gd")
const NUMBER := 1199  # a run whose picks hold the longest names
const SCORES := [[17, 7], [24, 14], [10, 7], [21, 17], [14, 24], [28, 21], [17, 10], [10, 21]]
const STATS := ["TOTAL YARDS", "RUSHING", "PASSING", "PLAYS", "BIG PLAYS", "TURNOVERS", "LONGEST PLAY"]
const WIN_STATS := [[242, 169], [118, 71], [124, 98], [21, 19], [3, 1], [0, 2], [38, 27]]
const LOSS_STATS := [[181, 255], [64, 152], [117, 103], [20, 21], [1, 3], [2, 0], [31, 44]]


static func start(picks := 8) -> Season:
	var run: Season = Season.begin("OWLS", "2340c4", "STANDARD", NUMBER)
	run.decide("pick_heads", [run.heads[0][0], run.heads[1][0]])
	for i in picks:
		run.decide("draft", [i % 3])
	return run


## The season so far is played: the shop before this week opens.
static func week(number: int) -> Season:
	var run := start()
	while run.week < number:
		var score: Array = SCORES[run.week - 1]
		run._remember(score, "WIN" if score[0] > score[1] else "LOSS")
		run._open_shop()
	return run


static func _offer(kind: String, name := "", side := "", family := -1) -> Dictionary:
	return {kind = kind, name = name, side = side, family = family, bought = false}


static func first_shop() -> Season:
	var run := week(1)
	run.shop.offers = {
		TEAM = [_offer("ASSISTANT", "VERTICAL THREAT"), _offer("UPGRADE", "POWER", "offense", 2), _offer("UPGRADE", "STAMINA", "offense", 3), _offer("UPGRADE", "POWER", "defense", 1)],
		PLAYBOOK = [_offer("NEW PLAY", "", "", 0), _offer("SCHEME", "", "", 3), _offer("REMOVE ONE CARD"), _offer("NEW PLAY", "", "", 2)]}
	_check(run)
	return run


## Every offer set above is one this shop could really draw.
static func _check(run: Season) -> void:
	var made: Dictionary = run.shop.offers
	run.shop.offers = {TEAM = [], PLAYBOOK = []}
	for section in made:
		for one in made[section]:
			var real: Array = run.shop._choices(section, one.kind)
			if not real.any(func(other): return run.shop._same(one, other)):
				printerr("ERROR: the shop never offers ", one)
	run.shop.offers = made


## Everything open, five coaches, one offer bought, and AP for all the rest but Bye Week.
static func late_shop() -> Season:
	var run := week(8)
	run.team.assistants.assign(["FOURTH-QUARTER CONDITIONING", "OPEN FIELD", "BALL-SECURITY CLINIC", "IRON LUNGS", "GROUND GAME"])
	run.team.offense_upgrades[1].assign(["POWER", "POWER 2", "BIG PLAY 2"])
	run.team.offense_upgrades[0].assign(["POWER 2"])
	run.team.defense_upgrades[2].assign(["POWER 2", "TURNOVER"])
	run.shop.slots = {TEAM = 6, PLAYBOOK = 6}
	var transfer := _offer("TRANSFER", "", "offense", 1)
	transfer.player = Teams.transfer("HOME RUN", false, ["power", "chance"])
	run.shop.offers = {
		TEAM = [_offer("ASSISTANT", "TWO-MINUTE DRILL"), _offer("UPGRADE", "POWER 2", "offense", 2), transfer, _offer("BYE WEEK"), _offer("UPGRADE", "TURNOVER 3", "defense", 3), _offer("UPGRADE", "STAMINA 2", "offense", 3)],
		PLAYBOOK = [_offer("NEW PLAY", "FRESH LEGS", "", 1), _offer("NEW PLAY", "REPEAT", "", 3), _offer("SCHEME", "", "", 0), _offer("CARD UPGRADE"), _offer("REMOVE ONE CARD"), _offer("CHALLENGE")]}
	_check(run)
	run.shop.ap = 7
	run.decide("buy", ["TEAM", 4])
	return run


## The shop as it would be with this offer bought, for a box that compares: {view, pointed, after}.
static func pointing(run: Season, section: String, slot: int) -> Dictionary:
	var copy := Shop.new(run.team.duplicate(true), 0)
	copy.from_save(run.shop.to_save())
	copy.ap = 99
	var why := copy.buy(section, slot)
	assert(why == "", why)
	return {view = run.shop_view(), pointed = [section, slot], after = copy.view()}


## One offer of each rarity from that shop, none of them blocked.
static func one_of_each(run: Season) -> Array:
	var shown: Dictionary = run.shop_view().sections
	return [shown.PLAYBOOK.offers[2], shown.TEAM.offers[1], shown.TEAM.offers[2], shown.TEAM.offers[0]].map(func(one): return one.merged({why = ""}, true))


## A match just played, and the stats it would have counted: {season, rival, score, won, stats: [[name, yours, theirs], ...]}.
static func result(number: int) -> Dictionary:
	var run := week(number)
	var rival := run.next_rival()
	var score: Array = SCORES[number - 1]
	var won: bool = score[0] > score[1]
	run._remember(score, "WIN" if won else "LOSS")
	var counted: Array = WIN_STATS if won else LOSS_STATS
	return {season = run.season_view(), rival = rival, score = score, won = won, stats = range(STATS.size()).map(func(i): return [STATS[i]] + counted[i])}


## A pick, with one of the three highlighted: {view, heads, on}.
static func pick(number: int, on: int) -> Dictionary:
	var run := start(number - 1)
	return {view = run.draft_view(), on = on, heads = run.team.heads.map(func(one): return {name = one, when = Season.Perks.when(Season.Perks.HEAD, one), line = Season.Perks.line(Season.Perks.HEAD, one)})}


## The six coaches offered, and which are picked: {sides, on: [offense, defense], -1 for none}.
static func staff(on: Array) -> Dictionary:
	return {sides = Season.begin("OWLS", "2340c4", "STANDARD", NUMBER).heads_view(), on = on}
