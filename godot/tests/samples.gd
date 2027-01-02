extends RefCounted
## The moments the pictures show: each is a real run (rules/season.gd) moved to that week. Only a finished match's stats are made up, and add up.

const Season = preload("res://rules/season.gd")
const Teams = preload("res://rules/teams.gd")
const Shop = preload("res://rules/shop.gd")
const NUMBER := 1199  # a run whose picks hold the longest names
const SCORES := [[17, 7], [24, 14], [10, 7], [21, 17], [14, 24], [28, 21], [17, 10], [10, 21], [24, 13], [24, 14]]
const WON := [[118, 124, 21, 3, 0, 38], [71, 98, 19, 1, 2, 27]]  # both teams' numbers, in Match.COUNTED's order
const LOST := [[64, 117, 20, 1, 2, 31], [152, 103, 21, 3, 0, 44]]


static func start(picks := 8) -> Season:  # -1: no coaches yet
	var run: Season = Season.begin("OWLS", "2340c4", "STANDARD", NUMBER)
	if picks < 0:
		return run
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
		PLAYBOOK = [_offer("NEW CARD", "", "", 0), _offer("SCHEME", "", "", 3), _offer("REMOVE ONE CARD"), _offer("NEW CARD", "", "", 2)]}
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
		PLAYBOOK = [_offer("NEW CARD", "FRESH LEGS", "", 1), _offer("NEW CARD", "REPEAT", "", 3), _offer("SCHEME", "", "", 0), _offer("CARD UPGRADE"), _offer("REMOVE ONE CARD"), _offer("NEW CARD", "CHALLENGE")]}
	_check(run)
	run.shop.ap = 7
	run.decide("buy", ["TEAM", 4])
	return run


## The Transfer on offer there was bought: the RB is someone else now, and so is the picture on NEW OUTSIDE RUN.
static func transfer_bought() -> Season:
	var run := late_shop()
	run.decide("buy", ["TEAM", 2])
	return run


## Week 1, with too little AP left for anything but an upgrade.
static func poor_shop() -> Season:
	var run := first_shop()
	run.shop.ap = 3
	return run


## Six new cards at once, from this one on: every bonus, each on another play, then the basic ones and Challenge.
static func every_bonus(from := 0) -> Season:
	var run := late_shop()
	var all := Shop.Items.TABLE["NEW CARD"].keys().filter(func(name): return name and name != "CHALLENGE")
	all = range(all.size()).map(func(i): return _offer("NEW CARD", all[i], "", (i + 1) % 4)) + [1, 2, 3, 0].map(func(family): return _offer("NEW CARD", "", "", family)) + [_offer("NEW CARD", "CHALLENGE")]
	run.shop.offers.PLAYBOOK = all.slice(from, from + 6)
	_check(run)
	return run


## One offer of each rarity from that shop, none of them blocked.
static func one_of_each(run: Season) -> Array:
	var shown: Dictionary = run.shop_view().sections
	return [shown.PLAYBOOK.offers[2], shown.TEAM.offers[1], shown.TEAM.offers[2], shown.TEAM.offers[0]].map(func(one): return one.merged({why = ""}, true))


## That week's match has just ended, and its last panel was read.
static func played(number: int) -> Season:
	return _over(week(number), SCORES[number - 1])


static func _over(run: Season, score: Array) -> Season:
	run.decide("leave_shop")
	run.game.phase = run.Match.Phase.OVER
	run.game.score = score
	run.game._counts = WON if score[0] > score[1] else LOST
	return run


static func first_play(run := late_shop()) -> Season:
	run.decide("leave_shop")
	run.decide("call_toss", [true])
	var Phase = run.Match.Phase
	while run.game.phase != Phase.OFFENSE:
		var next: Array = {Phase.CHOICE: ["choose_ball", [true]], Phase.KICK: ["kick"], Phase.SCHEME: ["choose_scheme", [0]]}[run.game.phase]
		run.callv("decide", next)
	run.decide("seen")
	return run


## Late in a run, with about as much bought as a run can hold.
static func full() -> Season:
	var run := late_shop()
	run.team.offense_upgrades.assign([["POWER", "POWER 2", "STAMINA"], ["POWER", "POWER 2", "BIG PLAY 2"], ["POWER 3", "POWER 3", "STAMINA 2", "BIG PLAY"], ["BIG PLAY 4"]])
	run.team.defense_upgrades.assign([["POWER", "SCHEME", "SCHEME"], ["TURNOVER"], ["POWER 2", "TURNOVER", "SCHEME"], ["TURNOVER 3", "POWER 4", "TURNOVER 2"]])
	_add_cards(run, [[0, "WEAR DOWN"], [0, "REPEAT"], [0, "WEAR DOWN"], [1, "FRESH LEGS"], [1, "SWITCH"], [2, "COPIES"], [2, "LAST 2:00"], [2, "COPIES"], [3, "GROWS"], [3, "RED ZONE"], [-1, "CHALLENGE"]])
	run.team.cards[0].upgrades.append("WINDOW")
	run.team.cards[-3].upgrades.append("WINDOW")
	return run


static func _add_cards(run: Season, all: Array) -> void:  # [play, special card, and maybe that it is upgraded]
	for one in all:
		run.team.cards.append({id = run.shop.next_card, family = one[0], effect = one[1], upgrades = ["WINDOW"] if one.size() > 2 else []})
		run.shop.next_card += 1


## More different cards than a column has room for: ten for each pass, half of them upgraded.
static func ten_cards() -> Season:
	var run := full()
	run.team.cards = run.team.cards.filter(func(card): return card.family < 2)
	for family in [2, 3]:
		_add_cards(run, [[family, ""], [family, "", 1], [family, "SWITCH", 1], [family, "FRESH LEGS", 1], [family, "GROWS", 1], [family, "COPIES", 1], [family, "WEAR DOWN"], [family, "RED ZONE"], [family, "LAST 2:00"], [family, "REPEAT"]])
	return run


## In a match with that deck, and some of it drawn: of some cards, all.
static func some_drawn() -> Season:
	var run := first_play(full())
	var team = run.game._teams[0]
	team.draw = team.draw.filter(func(card): return (card.id if card is Dictionary else card) % 3)
	return run


static func bye_bought() -> Season:
	var run := late_shop()
	run.shop.ap = 8
	run.decide("buy", ["TEAM", 3])
	return run


static func after_bye() -> Season:
	var run := bye_bought()
	run.decide("leave_shop")
	return run


## In the playoffs: the shop before this round, or its news with "seen" false.
static func playoffs(round_number: int, seen := true) -> Season:
	var run := week(10)
	run.decide("leave_shop")
	_over(run, [24, 14])
	run.decide("finish_match")
	for i in round_number - 1:
		run.decide("seen")
		_over(run, [20 + i, 17])
		run.decide("finish_match")
	if seen:
		run.decide("seen")
	return run


static func playoff_result() -> Season:
	return _over(playoffs(2), [21, 24])


## That round was lost, or the last one won.
static func ended(round_number: int) -> Season:
	var run := _over(playoffs(round_number), [21, 24] if round_number < 3 else [24, 21])
	run.decide("finish_match")
	return run


## The third loss, in week 9.
static func fired() -> Season:
	var run := _over(week(9), [14, 24])
	run.decide("finish_match")
	return run
