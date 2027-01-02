extends SceneTree
## Every rule of the run around the match: draft, shop, rivals, season, playoffs.   Godot --headless --path godot --script tests/test_season.gd

const Season = preload("res://rules/season.gd")
const Shop = preload("res://rules/shop.gd")
const Items = preload("res://rules/shop_items.gd")
const Rivals = preload("res://rules/rivals.gd")
const Teams = preload("res://rules/teams.gd")
const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Match = preload("res://rules/match.gd")
const Dice = preload("res://rules/dice.gd")
const Careful = preload("res://tests/careful.gd")
const AnySeason = preload("res://tests/any_season.gd")
const Player = preload("res://tests/season_player.gd")
const P = Season.Phase
const STATS := ["power", "stamina", "chance"]

## Written out again on purpose: one price for each kind, and the week each item unlocks.
const PRICES := {"UPGRADE": 2, "SCHEME": 2, "NEW CARD": 2, "ASSISTANT": 4, "TRANSFER": 5, "REMOVE ONE CARD": 2, "CARD UPGRADE": 4, "BYE WEEK": 6}
const WEEKS := {
	1: ["UPGRADE POWER", "UPGRADE STAMINA", "UPGRADE BIG PLAY", "SCHEME ", "NEW CARD ", "REMOVE ONE CARD ",
		"ASSISTANT VERTICAL THREAT", "ASSISTANT GO-FOR-IT COACH", "ASSISTANT OPEN FIELD", "ASSISTANT BOMBS AWAY", "ASSISTANT IRON LUNGS"],
	3: ["UPGRADE POWER 2", "UPGRADE STAMINA 2", "UPGRADE BIG PLAY 2", "UPGRADE TURNOVER", "NEW CARD REPEAT", "NEW CARD RED ZONE", "NEW CARD LAST 2:00",
		"ASSISTANT BALL-SECURITY CLINIC", "ASSISTANT AIR SHOW", "ASSISTANT FOURTH-QUARTER CONDITIONING", "ASSISTANT RUN STUFFERS"],
	5: ["UPGRADE POWER 3", "UPGRADE STAMINA 3", "UPGRADE BIG PLAY 3", "UPGRADE TURNOVER 2", "NEW CARD SWITCH", "NEW CARD COPIES", "NEW CARD FRESH LEGS",
		"ASSISTANT GROUND GAME", "ASSISTANT BALANCED ATTACK", "ASSISTANT PASS BLANKET", "TRANSFER ", "NEW CARD CHALLENGE", "CARD UPGRADE "],
	7: ["UPGRADE POWER 4", "UPGRADE STAMINA 4", "UPGRADE BIG PLAY 4", "UPGRADE TURNOVER 3", "NEW CARD GROWS", "NEW CARD WEAR DOWN", "ASSISTANT TWO-MINUTE DRILL", "ASSISTANT FRONT SEVEN FILM", "BYE WEEK "],
}

## Every offer of 24 random runs, recorded before step 4D-3 changed how the shop looks. A change to what is sold, its chances, or its dice changes them: record
## them again then, and only then.
const OFFERS := ["13b43b533391", "57b6fab845fe", "d14cff850f2d", "0e5cdc859fa5", "ef02854f0432", "dd6f463ba66e", "6f16f0a1b318", "6b2be4698eab", "f6a33ee01069", "980be31ba3eb", "b599fc934b45", "7e8c59976fa3", "d65e9388ed18", "cdde8a474481", "f7dc2ac1e559", "f299ffe4f270", "bf6661cdefed", "59cee7cc1621", "9e1b99633483", "05fc479a9d4e", "38971fd2e789", "8cf63828b9b5", "b9ad89de6cad", "f47e892fb5ee"]

var checks := 0
var wrong := 0


func same(got, wanted, about: String) -> void:
	checks += 1
	if got != wanted:
		wrong += 1
		if wrong < 20:
			print("WRONG %s: %s, not %s" % [about, got, wanted])


func _initialize() -> void:
	start_and_draft()
	prices_and_unlocks()
	odds()
	same_offers()
	slots_and_days()
	coaches()
	upgrades()
	many_upgrades()
	transfers()
	cards()
	bye_weeks()
	rivals()
	small_power()
	labels()
	playoffs()
	endings()
	secrets()
	print("SEASON %d checks, wrong: %d" % [checks, wrong])
	quit(1 if wrong else 0)


## A run in its first shop, with the first of everything offered.
func shopping(number := 1, heads := []) -> Season:
	var run: Season = Season.begin("OWLS", "2340c4", "STANDARD", number)
	if heads:
		run.heads = [[heads[0]], [heads[1]]]
	run.decide("pick_heads", [run.heads[0][0], run.heads[1][0]])
	for i in 8:
		run.decide("draft", [0])
	return run


func offer(kind: String, name := "", side := "", family := -1) -> Dictionary:
	return {kind = kind, name = name, side = side, family = family, bought = false}


## Puts it in the section's first slot and buys it.
func buy(run: Season, what: Dictionary, card := -1) -> String:
	var section := "TEAM" if Items.ODDS.TEAM.has(what.kind) else "PLAYBOOK"
	run.shop.offers[section][0] = what
	return run.decide("buy", [section, 0, card]).why


func result(run: Season, score: Array) -> void:
	run.decide("leave_shop")
	run.game.phase = Match.Phase.OVER
	run.game.score = score
	run.decide("finish_match")


func start_and_draft() -> void:
	var strengths := {}
	for number in 60:
		var run: Season = Season.begin("OWLS", "2340c4", "EASY", number)
		for side in 2:
			var names := {}
			for coach in run.heads_view()[side]:
				names[coach.name] = true
				same(Perks.for_defense(Perks.HEAD, coach.name), side == 1, "a coach for his side")
			same(names.size(), 3, "three different coaches")
		same(range(4).map(func(f): return run.team.cards.filter(func(c): return c.family == f and c.effect == "").size()), [2, 2, 2, 2], "the starting deck")
		same([run.decide("draft", [0]).why, run.decide("pick_heads", [run.heads[1][0], run.heads[0][0]]).why, run.phase], ["NOT NOW", "NOT ONE OF THE COACHES OFFERED", P.HEADS], "one thing at a time")
		run.decide("pick_heads", [run.heads[0][2], run.heads[1][1]])
		same(run.team.heads, [run.heads[0][2], run.heads[1][1]], "your two coaches")
		var taken := []
		for pick in 8:
			var view := run.draft_view()
			var defense := pick >= 4
			same([view.number, view.family, view.position, view.choices.size(), view.team.size()], [pick + 1, pick % 4, (Rules.DEFENDERS if defense else Rules.LEADS)[pick % 4], 3, pick], "pick %d" % pick)
			var perks: Array = view.choices.map(func(one): return one.perk)
			same(perks.size() == 3 and perks[0] != perks[1] and perks[1] != perks[2] and perks[0] != perks[2] and not perks.any(func(one): return one in taken or Perks.for_defense(Perks.PERK, one) != defense), true, "three new perks: %s" % [perks])
			var strong := {}
			for one in view.choices:
				var high := [one.power == 60, one.stamina == 60, one.chance == (2 if defense else 3)]
				var low := [one.power == 40, one.stamina == 40, one.chance == (-2 if defense else -3)]
				var normal := [one.power == 50, one.stamina == 50, one.chance == 0]
				same([high.count(true), low.count(true), normal.count(true)], [1, 1, 1], "one strength and one weakness: %s" % one)
				strong[high.find(true)] = true
				strengths[[high.find(true), low.find(true)]] = true
			same(strong.size(), 3, "each choice has another strength")
			var at := (number + pick) % 3
			taken.append(perks[at])
			run.decide("draft", [at])
			var signed := Teams.player_at(run.team, "defense" if defense else "offense", pick % 4)
			same(signed, {perk = perks[at], power = view.choices[at].power, stamina = view.choices[at].stamina, chance = view.choices[at].chance}, "he joins the team")
		same([run.phase, run.week, run.shop.ap], [P.SHOP, 1, 12], "then the first shop")
	same(strengths.size(), 6, "every pair of strength and weakness")


func prices_and_unlocks() -> void:
	var known := 0
	for kind in Items.TABLE:
		for name in Items.TABLE[kind]:
			known += 1
			same((kind + " " + name) in WEEKS.get(Items.UNLOCKS[Items.rarity(kind, name)], []), true, "%s %s unlocks when it should" % [kind, name])
	same(known, WEEKS.values().reduce(func(sum, all): return sum + all.size(), 0), "every item has a rarity")
	same(Items.PRICES, PRICES, "one price for each kind")
	same([Items.price("TRANSFER") > Items.price("ASSISTANT"), Items.price("TRANSFER") <= 6], [true, true], "a Transfer costs a little more than a coach")
	# the sizes: one for each rarity, each bigger than the one before. Turnover starts at Uncommon
	for one in [[Perks.PLAYER, "POWER"], [Perks.PLAYER, "BIG PLAY"], [Perks.PLAYER, "STAMINA"], [Perks.DEFENDER, "POWER"], [Perks.DEFENDER, "STAMINA"], [Perks.DEFENDER, "TURNOVER"]]:
		var before := 0
		var first := int(one[1] == "TURNOVER")
		for size in 4 - first:
			var name: String = one[1] + ["", " 2", " 3", " 4"][size]
			var row: Array = Perks.rows(one[0], name)[0]
			same(Items.rarity("UPGRADE", name), size + first, "%s's rarity" % name)
			same(absi(row[3]) > before, true, "%s is bigger than the size below it" % name)
			before = absi(row[3])
	for kind in [Perks.PLAYER, Perks.DEFENDER]:
		same(["", " 2", " 3", " 4"].map(func(size): return Perks.rows(kind, "STAMINA" + size)[0].slice(2)), [["stamina", 4], ["stamina", 8], ["stamina", 12], ["stamina", 16]], "stamina, for both sides")
	same(Items.TABLE.ASSISTANT.keys().all(func(name): return Perks.TABLE.ASSISTANT.has(name)) and Items.TABLE.ASSISTANT.size() == 14 and Items.TABLE["NEW CARD"].size() == Perks.TABLE.CARD.size() + Perks.TABLE[Perks.SPECIAL].size() + 1, true, "everything that acts in a match is sold")
	for week in [1, 2, 3, 4, 5, 6, 7, 0]:  # 0: a playoff shop
		var seen := {}
		var team := shopping(1, ["RUN HEAVY", "TAKEAWAYS"]).team
		team.offense_stamina.assign([40, 40, 40, 40])
		team.offense_perks.assign(["CLUTCH", "CLUTCH", "CLUTCH", "CLUTCH"])
		for number in {1: 40, 2: 40, 3: 60, 4: 60, 5: 90, 6: 90}.get(week, 150):
			var shop := Shop.new(team, number + 1000 * week)
			shop.slots = {TEAM = 6, PLAYBOOK = 6}
			shop.open(week if week else 10, week == 0)
			for section in shop.view().sections.values():
				for one in section.offers:
					seen[one.kind + " " + one.name] = true
					same(one.price, PRICES[one.kind], "the price of %s %s in week %d" % [one.kind, one.name, week])
		var wanted := []
		for first in WEEKS:
			wanted += WEEKS[first].filter(func(key): return (first <= week or week == 0) and not (week == 0 and key == "BYE WEEK "))
		wanted.sort()
		var got := seen.keys()
		got.sort()
		same(got, wanted, "what week %d sells" % week)


## No kind crowds out the rest, every unlocked rarity is equally likely, and nothing is on offer twice.
func odds() -> void:
	var counts := {}
	var total := {TEAM = 0, PLAYBOOK = 0}
	for number in 300:
		var run := shopping(number % 20)
		var shop := Shop.new(run.team, number)
		shop.slots = {TEAM = 6, PLAYBOOK = 6}
		shop.open([1, 4, 8][number % 3], false)
		for section in total:
			same(shop.offers[section].size(), 6, "six offers")
			for i in 6:
				var one: Dictionary = shop.offers[section][i]
				counts[one.kind] = counts.get(one.kind, 0) + 1
				total[section] += 1
				for j in i:
					same(Shop._same(one, shop.offers[section][j]), false, "nothing twice")
		same(shop.offers.TEAM[0].kind, "ASSISTANT", "TEAM's first slot is a coach")
	same([counts.UPGRADE < 0.6 * total.TEAM, counts["NEW CARD"] < 0.7 * total.PLAYBOOK, counts["BYE WEEK"] > 0], [true, true, true], "nothing crowds the shop: %s of %s" % [counts, total])
	# only Common in weeks 1 and 2, half each in 3 and 4, a third each in 5 and 6, a quarter each from 7 on: by the rule, then as drawn
	for one in [["TEAM", "UPGRADE"], ["TEAM", "ASSISTANT"], ["PLAYBOOK", "NEW CARD"]]:
		for week in [1, 3, 5, 7]:
			var shop := shopping(3).shop
			shop.week = week
			var unlocked: int = (week + 1) / 2
			var drawn := [0, 0, 0, 0]
			for i in 1200:
				shop.offers = {TEAM = [offer("BYE WEEK")] if one[1] == "UPGRADE" else [], PLAYBOOK = []}  # TEAM's first is always a coach
				if i == 0:
					var all: Array = shop._choices(one[0], one[1])
					var weights: Array = shop._weights(all)
					var share := [0.0, 0.0, 0.0, 0.0]
					for j in all.size():
						share[Items.rarity(one[1], all[j].name)] += weights[j]
					same(share.map(func(part): return roundi(part * 100)), range(4).map(func(which): return 100 if which < unlocked else 0), "%s in week %d" % [one[1], week])
				shop._draw(one[0])
				var got: Dictionary = shop.offers[one[0]][-1]
				if got.kind == one[1]:
					drawn[Items.rarity(got.kind, got.name)] += 1
			var sum: int = drawn.reduce(func(a, b): return a + b, 0)
			var even := 1.0 / unlocked
			same([sum > 200, range(4).all(func(which): return absf(drawn[which] / float(sum) - (even if which < unlocked else 0.0)) <= 4.5 * sqrt(even * (1.0 - even) / sum))], [true, true], "%s drawn in week %d: %s" % [one[1], week, drawn])
	# a rarity that has nothing left to offer leaves its share to the others
	var full := shopping(3).shop
	full.week = 3
	full.team.assistants.assign(Items.TABLE.ASSISTANT.keys().filter(func(name): return Items.rarity("ASSISTANT", name) == 0))
	full.offers = {TEAM = [], PLAYBOOK = []}
	same(full._choices("TEAM", "ASSISTANT").map(func(one): return Items.rarity("ASSISTANT", one.name)).min(), 1, "only what has something to offer")


func slots_and_days() -> void:
	var run := shopping()
	var shop := run.shop
	same([shop.offers.TEAM.size(), shop.offers.PLAYBOOK.size()], [4, 4], "four slots each")
	same([run.decide("buy", ["TEAM", 4]).why, run.decide("buy", ["TEAM", 6]).why, run.decide("buy", ["NOWHERE", 0]).why, run.decide("buy", ["TEAM"]).why], ["UNLOCK THIS SLOT FIRST", "NOTHING THERE", "NOTHING THERE", "NOT NOW"], "slots that aren't there")
	shop.ap = 13
	same([run.decide("unlock_slot", ["TEAM"]).why, shop.ap, shop.offers.TEAM.size(), run.shop_view().sections.TEAM.unlock_price], ["", 9, 5, 5], "slot 5 costs 4")
	same([run.decide("unlock_slot", ["TEAM"]).why, shop.ap, shop.offers.TEAM.size(), run.shop_view().sections.TEAM.unlock_price], ["", 4, 6, 0], "slot 6 costs 5")
	same([run.decide("unlock_slot", ["TEAM"]).why, run.decide("unlock_slot", ["PLAYBOOK"]).why, shop.ap], ["NO MORE SLOTS", "", 0], "each section has its own")
	same(run.decide("unlock_slot", ["PLAYBOOK"]).why, "NOT ENOUGH AP", "no AP left")
	shop.ap = 6
	var before: Array = shop.offers.TEAM.duplicate(true)
	for day in 3:
		same([run.shop_view().next_day_price, run.decide("next_day").why], [day + 1, ""], "Next Day %d" % day)
	same([shop.ap, run.decide("next_day").why, shop.offers.TEAM != before, shop.offers.TEAM.size()], [0, "NOT ENOUGH AP", true, 6], "it costs 1, 2, 3")
	shop.ap = 7
	same(buy(run, offer("UPGRADE", "POWER", "offense", 1)), "", "a purchase")
	same([shop.ap, run.shop_view().sections.TEAM.offers[0].bought, run.decide("buy", ["TEAM", 0]).why], [5, true, "ALREADY BOUGHT"], "it stays, marked as bought")
	run.decide("next_day") if shop.day == 1 else null
	result(run, [7, 0])
	same([run.week, shop.ap, shop.day, shop.offers.TEAM.size(), shop.offers.PLAYBOOK.size(), shop.offers.TEAM.any(func(one): return one.bought)], [2, 17, 1, 6, 5, false], "the next shop: what was left and 12 more, day 1, the same slots")


func coaches() -> void:
	same(Shop.sell_price(), 2, "half back for any coach")
	var run := shopping(1, ["RUN HEAVY", "TAKEAWAYS"])
	run.shop.ap = 100
	run.shop.week = 3
	var names: Array = Items.TABLE.ASSISTANT.keys()
	for i in 5:
		same(buy(run, offer("ASSISTANT", names[i])), "", "coach %d" % i)
	same([run.team.assistants.size(), run.shop.ap, buy(run, offer("ASSISTANT", names[5])), run.shop.ap], [5, 80, "SELL A COACH FIRST", 80], "five at most")
	run.shop.next_day()
	same([run.shop.offers.TEAM[0].kind, run.shop.why_not("TEAM", 0), run.shop.offers.TEAM.any(func(one): return one.name in run.team.assistants and one.kind == "ASSISTANT")], ["ASSISTANT", "SELL A COACH FIRST", false], "one is still on offer, and never one you own")
	same([run.decide("sell", [names[0]]).why, run.shop.ap, run.team.assistants.size(), run.decide("sell", [names[0]]).why, run.decide("sell", ["RUN HEAVY"]).why], ["", 81, 4, "YOU DON'T HAVE THAT COACH", "YOU DON'T HAVE THAT COACH"], "selling")
	run.shop.offers.TEAM[1] = offer("ASSISTANT", names[5])
	same(run.decide("buy", ["TEAM", 1]).why, "", "and there is room again")
	# someone who owns every coach unlocked so far still gets a full shop
	run = shopping(1, ["RUN HEAVY", "TAKEAWAYS"])
	run.team.assistants.assign(Items.TABLE.ASSISTANT.keys().filter(func(name): return Items.rarity("ASSISTANT", name) == Items.COMMON))
	run.shop._fill()
	same([run.team.assistants.size(), run.shop.offers.TEAM.size(), run.shop.offers.TEAM.any(func(one): return one.kind == "ASSISTANT")], [5, 4, false], "no coach left to offer in week 1")


## No stamina upgrade is offered or sold that would do nothing, or no more than a smaller size would, and what the shop shows is what
## the match plays with.
func upgrades() -> void:
	# [side, his stamina, upgrades he has, your coaches, his perk, the sizes worth having]
	for one in [["offense", 40, [], [], "", [1, 2, 3, 4]], ["offense", 70, ["STAMINA 4"], [], "", [1, 2, 3, 4]], ["offense", 70, ["STAMINA 4", "STAMINA 2"], [], "", [1, 2]], ["offense", 70, ["STAMINA 4", "STAMINA"], ["FOURTH-QUARTER CONDITIONING"], "", []],
			["offense", 40, [], [], "IRON MAN", []], ["defense", 40, [], [], "", [1, 2, 3, 4]], ["defense", 60, ["STAMINA 4", "STAMINA 4"], [], "", [1, 2]], ["defense", 60, ["STAMINA 4", "STAMINA 4"], ["IRON LUNGS"], "", []]]:
		_stamina(one)
	for number in 200:
		var team := Teams.random(Dice.new("team", number))
		var made := Match.new(team, Teams.rival(number), number)
		made.start_with(Match.YOU)
		made._new_drive(Match.YOU, 25)
		made._teams[0].hand = Rules.FAMILIES.map(func(f): return {id = 100 + f, family = f, effect = ""})
		for side in ["offense", "defense"]:
			var shown: Array = made.hand() if side == "offense" else made.schemes()
			for one in shown:
				var usual := Match.usual(team, side, one.family)
				same([one.uses, one.stamina], [Rules.play_cost(usual.stamina) if side == "offense" else Rules.lead_cost(usual.stamina), Rules.FULL], "the match's stamina, team %d" % number)
				if side == "defense":
					same(one.power, usual.power, "the match's defenders")
	var run := shopping(2, ["RUN HEAVY", "SAME DEFENSE"])
	var seen := {}
	for i in 200:
		run.shop.open(10, true)
		for one in run.shop.offers.TEAM:
			seen["%s %s" % [one.side, one.name]] = true
	same([seen.has(" IRON LUNGS"), seen.has("defense STAMINA"), seen.has("defense STAMINA 4")], [true, true, true], "IRON LUNGS with Same Defense, and stamina for a defender")


func _stamina(one: Array) -> void:
	var run := shopping(3, ["RUN HEAVY", "TAKEAWAYS"])
	var side: String = one[0]
	run.shop.ap = 100
	run.shop.week = 7
	run.team.offense_perks.assign(["CLUTCH", "CLUTCH", one[4] if one[4] else "CLUTCH", "CLUTCH"])
	run.team[side + "_stamina"][2] = one[1]
	run.team[side + "_upgrades"][2].assign(one[2])
	run.team.assistants.assign(one[3])
	var able: Array = run.shop._choices("TEAM", "UPGRADE").filter(func(what): return what.side == side and what.family == 2 and what.name.begins_with("STAMINA")).map(func(what): return maxi(1, what.name.right(1).to_int()))
	able.sort()
	var wanted: Array = one[5]
	same(able, wanted, "stamina upgrades for %s" % [one])
	for size in [1, 2, 3, 4]:
		run.shop.ap = 100
		var had: Array = run.team[side + "_upgrades"][2].duplicate()
		same(buy(run, offer("UPGRADE", Shop.STAMINA_SIZES[size - 1], side, 2)), "" if size in wanted else "HE DOESN'T NEED IT", "buying size %d for %s" % [size, one])
		run.team[side + "_upgrades"][2].assign(had)


## 1, 5, 20, and 50 of each on one player: the card holds, is never over 100%, and rolls exactly what it shows.
func many_upgrades() -> void:
	for count in [1, 5, 20, 50]:
		for kind in ["POWER", "POWER 4", "STAMINA", "BIG PLAY", "BIG PLAY 4", "TURNOVER", "TURNOVER 3", "SCHEME"]:
			for family in 4:
				var team := Teams.whole(Teams.balanced(false).duplicate(true))
				var defense: bool = not Perks.TABLE.PLAYER.has(kind)
				for i in count:
					for side in [["offense_upgrades", Perks.PLAYER], ["defense_upgrades", Perks.DEFENDER]]:
						if Perks.TABLE[side[1]].has(kind):
							team[side[0]][family].append(kind)
				var made := Match.new(team, Teams.make_rival("X", "ffffff", true, true, [50, 50, 50, 50]), 5)
				made._new_drive(Match.RIVAL if defense else Match.YOU, 40)
				var side := 1 if defense else 0
				made._teams[side].hand = Rules.FAMILIES.map(func(f): return {id = 100 + f, family = f, effect = ""})
				made._schemes[1 - side] = made._read_scheme(1 - side, family if defense else Rules.OPPOSITES[family], false)
				for left in [960, 480, 0]:
					made._teams[side].offense_left[family] = left
					var card: Dictionary = made._read_hand(side, false)[family]
					var chances := [card.turnover, card.miss, card.loss, card.big_play]
					same(card.low >= Rules.PLAYS[family].low and card.low < card.high and card.high <= card.range_high and chances.min() >= 0 and chances.reduce(func(a, b): return a + b) <= 100, true, "%d x %s on play %d: %s" % [count, kind, family, chances])
					# every hundredth of the die, one each: exactly as many of each ending as the card says
					var seen := {turnover = 0, incompletion = 0, loss = 0, big_play = 0, gain = 0}
					for i in 100:
						made._dice = Exact.new((i + 0.5) / 100)
						seen[made._roll(card).result] += 1
					same([seen.turnover, seen.incompletion, seen.loss, seen.big_play], chances, "it rolls what it shows")
				if kind.begins_with("BIG PLAY") and count == 50:
					made._teams[0].offense_left[family] = Rules.FULL
					same(made._read_hand(0, false)[family].big_play, 100, "50 big play upgrades")


class Exact:
	var at: float
	func _init(where: float) -> void: at = where
	func roll() -> float: return at
	func between(low: int, _high: int) -> int: return low


func transfers() -> void:
	var seen := {}
	for number in 80:
		var run := shopping(number)
		run.shop.ap = 50
		run.shop.week = 5
		var side: String = ["offense", "defense"][number % 2]
		var family := number / 2 % 4
		var upgrades := ["POWER", "BIG PLAY", "POWER"] if side == "offense" else ["POWER", "SCHEME", "TURNOVER", "SCHEME"]
		run.team[side + "_upgrades"][family].append_array(upgrades)
		for other in Shop.SIDES:  # only his own position has its Transfer left, so it comes up soon
			for f in 4:
				if other != side or f != family:
					run.shop.transfers.append("%s %d" % [other, f])
		while not run.shop.offers.TEAM.any(func(one): return one.kind == "TRANSFER" and one.side == side and one.family == family):
			run.shop._fill()
		var at: int = range(4).filter(func(i): return run.shop.offers.TEAM[i].kind == "TRANSFER" and run.shop.offers.TEAM[i].side == side and run.shop.offers.TEAM[i].family == family)[0]
		var shown: Dictionary = run.shop_view().sections.TEAM.offers[at]
		var old := Teams.player_at(run.team, side, family)
		same(shown.loses.map(func(one): return [one.name, one.count]), [["POWER", 2], ["BIG PLAY", 1]] if side == "offense" else [["POWER", 1], ["TURNOVER", 1]], "what will be lost")
		same([shown.replaces.perk, shown.replaces.power, shown.replaces.now], [old.perk, old.power, old.power + (4 if side == "offense" else 2)], "who will be replaced")
		var who: Dictionary = shown.player
		var stats := [who.power == 60 + Teams.TRANSFER_POWER, who.stamina == 60 + Teams.TRANSFER_STAMINA, who.chance == (3 if side == "offense" else 2)]
		same([stats.count(true), int(who.power == 50 + Teams.TRANSFER_POWER) + int(who.stamina == 50 + Teams.TRANSFER_STAMINA) + int(who.chance == 0)], [2, 1], "two strengths and no weakness: %s" % who)
		seen[stats.find(false)] = true
		seen[who.perk] = true
		var others: Dictionary = run.team.duplicate(true)
		same([run.decide("buy", ["TEAM", at]).why, run.shop.ap, Teams.player_at(run.team, side, family), run.team[side + "_upgrades"][family]], ["", 45, who, [] if side == "offense" else ["SCHEME", "SCHEME"]], "he takes the spot")
		for name in others:
			if others[name] is Array and others[name].size() == 4 and name != "cards":
				same(range(4).filter(func(f): return f != family and others[name][f] != run.team[name][f]), [], "nobody else changes")
		for i in 12:
			run.shop._fill()
			same(run.shop.offers.TEAM.any(func(one): return one.kind == "TRANSFER" and one.side == side and one.family == family), false, "one a position each run")
	same(seen.size(), 3 + 12, "every pair of strengths, and every perk")


func cards() -> void:
	var run := shopping(4)
	var shop := run.shop
	shop.ap = 100
	same([buy(run, offer("NEW CARD", "GROWS", "", 2)), run.team.cards[-1]], ["", {id = 9, family = 2, effect = "GROWS", upgrades = []}], "a new card joins the deck")
	# removing: once a shop, any card, or none and nothing paid
	shop.offers.PLAYBOOK[1] = offer("REMOVE ONE CARD")
	var before := JSON.stringify(run.to_save())
	same([run.decide("buy", ["PLAYBOOK", 1]).why, run.decide("buy", ["PLAYBOOK", 1, 77]).why, JSON.stringify(run.to_save()) == before], ["PICK A CARD", "PICK A CARD", true], "not picking pays nothing")
	same([run.decide("buy", ["PLAYBOOK", 1, 3]).why, run.team.cards.map(func(card): return card.id), shop.ap], ["", [1, 2, 4, 5, 6, 7, 8, 9], 96], "that exact card is gone")
	for i in 40:
		shop._fill()
		same(shop.offers.PLAYBOOK.any(func(one): return one.kind == "REMOVE ONE CARD"), false, "once a shop")
	buy(run, offer("NEW CARD", "", "", 0))
	same(run.team.cards[-1].id, 10, "an id is never used again")
	run.team.cards.assign(run.team.cards.slice(0, 5))
	shop.open(2, false)
	same([buy(run, offer("REMOVE ONE CARD"), run.team.cards[0].id), run.team.cards.size()], ["", 4], "down to 4 cards")
	shop.open(3, false)
	same([buy(run, offer("REMOVE ONE CARD"), run.team.cards[0].id), shop._choices("PLAYBOOK", "REMOVE ONE CARD")], ["A DECK NEEDS 4 CARDS", []], "never under 4")
	# upgrading one: once a shop, and once a card
	same([buy(run, offer("CARD UPGRADE"), run.team.cards[1].id), run.team.cards[1].upgrades, shop._choices("PLAYBOOK", "CARD UPGRADE")], ["", ["WINDOW"], []], "a card upgrade")
	shop.open(6, false)
	same([buy(run, offer("CARD UPGRADE"), run.team.cards[1].id), buy(run, offer("CARD UPGRADE"))], ["THAT CARD ALREADY HAS IT", "PICK A CARD"], "once on any one card")
	for card in run.team.cards:
		card.upgrades = ["WINDOW"]
	same(shop._choices("PLAYBOOK", "CARD UPGRADE"), [], "no card left to upgrade")


func bye_weeks() -> void:
	for week in range(1, Season.WEEKS + 1):
		var run := shopping(week)
		while run.week < week:
			result(run, [7, 0])
		run.shop.ap = 20
		var plan := range(week, Season.WEEKS).map(func(i): return run.teams[i].name)
		same([buy(run, offer("BYE WEEK")), run.shop.ap, run.shop_view().bye, run.shop._choices("TEAM", "BYE WEEK")], ["", 14, true, []], "a bye in week %d" % week)
		run.decide("leave_shop")
		same([run.history[-1].result, run.history[-1].rival, run.record()], ["BYE", run.teams[week - 1].name, [week - 1, 0]], "no win or loss")
		if week == Season.WEEKS:
			same([run.playoff_round, run.your_seed(), run.phase], [1, 1, P.SHOP], "straight to the playoffs")
			same(run.field.any(func(one): return one.name == run.history[-1].rival), false, "a team you never met isn't in them")
			run.shop.bye_bought = false
			same(run.shop._choices("TEAM", "BYE WEEK"), [], "never in a playoff shop")
			continue
		same([run.week, run.next_rival().name, run.shop.bye], [week + 1, plan[0], false], "the schedule doesn't move")
		result(run, [0, 7])
		same(run.record(), [week - 1, 1], "and only one match is skipped")


func rivals() -> void:
	for number in 30:
		var run: Season = Season.begin("falcons", "#D70000", "HARD", number)
		var names := {}
		for one in run.teams:
			names[one.name] = one.color
		same([names.size(), names.has("FALCONS"), "d70000" in names.values()], [20, false, false], "20 others, never your name or color")
		same(str(Rivals.draw(20, "falcons", "#D70000", number)) == str(run.teams), true, "the same run has the same teams")
		var strong := func(level: String, week: int, playoff_round: int): return Rivals.build(run.teams[0], Rivals.row(level, week, playoff_round), number)
		var first: Dictionary = strong.call("STANDARD", 1, 0)
		same(range(4).map(func(f): return first.team.cards.filter(func(c): return c.family == f and c.effect == "").size()), [2, 2, 2, 2], "in week 1 its deck is like yours")
		for level in Rivals.LEVELS:
			var before := []
			for step in range(1, 14):
				var made: Dictionary = strong.call(level, mini(step, 10), maxi(0, step - 10))
				var team: Dictionary = made.team
				var row := Rivals.row(level, mini(step, 10), maxi(0, step - 10))
				var sum := func(list: Array): return list.reduce(func(a, b): return a + b, 0)
				var now := [sum.call(team.offense) / 4.0, sum.call(team.defense) / 4.0, team.cards.filter(func(c): return c.effect != "").size(), sum.call(team.defense_upgrades.map(func(one): return one.size()))]
				same([absf(now[0] - 50 - row[0]) <= 1.0, absf(now[1] - 50 - row[1]) <= 1.0, now[2], now[3]], [true, true, row[2], row[3]], "%s, step %d" % [level, step])
				same((team.offense + team.defense).all(func(power): return power % 2 == 0), true, "in steps of 2")
				if before:
					same(range(4).all(func(i): return now[i] >= before[0][i]) and now[0] + now[1] > before[0][0] + before[0][1] and range(4).all(func(f): return team.offense[f] >= before[1][f] and team.defense[f] >= before[2][f]), true, "it grows")
				before = [now, team.offense, team.defense]
				same([team.cards.size(), team.cards.filter(func(c): return Rules.is_run(c.family) == made.run_heavy).size() >= 4, team.heads.size() + team.assistants.size() if team.has("heads") else 0, team.offense_perks + team.defense_perks], [8, true, 0, ["", "", "", "", "", "", "", ""]], "its deck, and no coaches or perks")


## +2 power is worth a fifth of +10: over a run, rivals' power is uneven enough that it adds a yard against one in five of them.
func small_power() -> void:
	for level in Rivals.LEVELS:
		var added := {2: 0, 4: 0, 6: 0, 8: 0, 10: 0}
		var matchups := 0
		for number in 40:
			var helped := 0
			var teams := Rivals.draw(13, "OWLS", "2340c4", number)
			for step in 13:
				var team: Dictionary = Rivals.build(teams[step], Rivals.row(level, mini(step + 1, 10), maxi(0, step - 9)), number).team
				for against in team.offense + team.defense:
					for yours in [40, 50, 52, 60, 68, 74]:  # what a run's players have
						matchups += 1
						for more in added:
							added[more] += Rules.power_yards(yours + more, against) - Rules.power_yards(yours, against)
						helped += Rules.power_yards(yours + 2, against) - Rules.power_yards(yours, against)
			same(helped > 0, true, "+2 power helps somewhere in every run")
		same(absi(added[10] - matchups) <= matchups * 0.01, true, "+10 power is a yard")
		for more in [2, 4, 6, 8]:
			same(absf(added[more] / float(added[10]) - more / 10.0) <= 0.03, true, "%s: +%d power is worth %d%% of +10: %s" % [level, more, more * 10, added])


## Its labels tell the truth: most of its plays, and most of its schemes, in nearly every match.
func labels() -> void:
	var untrue := [0, 0]
	var count := 240
	for number in count:
		var who: Dictionary = Rivals.draw(1, "OWLS", "2340c4", number)[0]
		var level: String = Rivals.LEVELS.keys()[number % 3]
		var step := number / 3 % 13 + 1
		var rival := Rivals.build(who, Rivals.row(level, mini(step, 10), maxi(0, step - 10)), number)
		var made := Match.new(Teams.whole(Teams.balanced().duplicate(true)), rival, number)
		same(made.rival.has("team"), false, "a match keeps their team to itself")
		while made.phase != Match.Phase.OVER:
			var choice := Careful.choose(made)
			made.callv(choice[0], choice[1])
		for i in 2:
			var past: Array = [made._rival_plays, made._rival_past][i]
			var own: int = past.filter(func(f): return Rules.is_run(f) == [who.run_heavy, who.blitz_heavy][i]).size()
			untrue[i] += int(own * 2 < past.size())
	same(untrue[0] <= count * 0.05 and untrue[1] <= count * 0.05, true, "untrue labels in %d matches: %s" % [count, untrue])


func playoffs() -> void:
	var fields := {}
	for losses in 3:
		for number in 20:
			var run := shopping(number)
			for week in Season.WEEKS:
				result(run, [0, 7] if week < losses else [7, 0])
			var view := run.season_view()
			same([run.your_seed(), run.phase, view.round_name, view.record], [losses + 1, P.SHOP, "QUARTERFINAL", [10 - losses, losses]], "seeded by %d losses" % losses)
			same(view.bracket[0].map(func(one): return [one[0].seed, one[1].seed]), [[1, 8], [4, 5], [3, 6], [2, 7]], "the pairs")
			var names := {}
			for one in run.field:
				names[one.name] = true
				fields["met" if run.history.any(func(h): return h.rival == one.name) else "new"] = true
			same([names.size(), run.field[losses].name], [8, "OWLS"], "eight teams")
			var foes := []
			for step in 3:
				var foe := run.next_rival()
				foes.append(foe.name)
				same(run.shop.playoffs, true, "a shop before each round")
				var played: Array = run.bracket_view()[step].filter(func(one): return one[0].you or one[1].you)[0]
				same(foe.name in [played[0].name, played[1].name], true, "the bracket's next rival")
				result(run, [7, 0])
				var done: Array = run.bracket_view()[step]
				same(done.all(func(one): return int(one[0].won) + int(one[1].won) == 1) and done.filter(func(one): return one.any(func(who): return who.won and who.you)).size() == 1, true, "every game has a winner, and you won yours")
				if step < 2:
					var through: Array = done.map(func(one): return one.filter(func(who): return who.won)[0].seed)
					same(run.bracket_view()[step + 1].map(func(one): return [one[0].seed, one[1].seed]), range(0, through.size(), 2).map(func(i): return [through[i], through[i + 1]]), "winners meet")
			same([run.phase, run.ending, run.history.size(), foes[0] != foes[1] and foes[1] != foes[2]], [P.OVER, "CHAMPION", 13, true], "three wins")
	same(fields.size(), 2, "teams you met, and reserves")


func endings() -> void:
	var run := shopping()
	for i in 3:
		same(run.season_view().losses_left, 3 - i, "losses left")
		result(run, [3, 10])
	same([run.phase, run.ending, run.week, run.history.size()], [P.OVER, "FIRED", 3, 3], "three losses")
	same([run.decide("leave_shop").why, run.decide("play", [1]).why, run.shop_view(), run.next_rival()], ["NOT NOW", "NOT NOW", {}, {}], "it is over")
	run = shopping()
	for week in Season.WEEKS:
		result(run, [0, 7] if week in [2, 5, 9] else [7, 0])
	same([run.ending, run.record(), run.bracket], ["FIRED", [7, 3], []], "a third loss in the last week")
	for lost_round in 3:
		run = shopping()
		for week in Season.WEEKS + lost_round:
			result(run, [7, 0])
		result(run, [6, 7])
		same([run.phase, run.ending, run.playoff_round, run.record()], [P.OVER, "ELIMINATED", lost_round + 1, [10, 0]], "a loss in round %d" % (lost_round + 1))


## The same run with the same choices is offered the same things.
func same_offers() -> void:
	for number in OFFERS.size():
		var dice := Dice.new("same offers", number)
		var run: Season = Season.begin("OWLS", "2340c4", "EASY", number)
		for family in 4:
			for side in ["offense", "defense"]:  # so strong that most runs are long
				run.team[side + "_upgrades"][family].append_array(["POWER", "POWER", "POWER", "POWER", "POWER"])
		var all := []
		while run.phase != P.OVER:
			if run.phase == P.SHOP:
				all.append([run.week, run.shop.day, run.shop.ap, run.shop.offers.duplicate(true)])
			var choice := AnySeason.pick(run, dice)
			run.decide(choice[0], choice[1])
		same(JSON.stringify(all, "", true).sha256_text().left(12), OFFERS[number], "all offers of run %d" % number)


## The rival's defenders and schemes are given numbers that nothing else can be. No view, event, or line of the story may hold one.
func secrets() -> void:
	var held := []
	var hide := func(run):
		if run._rival:
			run._rival.team.defense = [-7731, -7732, -7733, -7734]  # so weak that the run goes far
			for family in 4:
				run._rival.team.defense_upgrades[family] = []
				run._rival.team.defense_upgrades[family].resize(611 + family)
				run._rival.team.defense_upgrades[family].fill("SCHEME")
	for number in 4:
		var run: Season = Season.begin("OWLS", "2340c4", "EASY", number)
		var spy := Spy.new(run, hide)
		Player.play(spy, func(line): held.append(line), Player.who(["good", "new"][number % 2]))
		held.append_array(spy.heard)
	same(held.size() > 500 and "BEAT the" in "".join(held), true, "enough was said")
	var words := "\n".join(held)
	for secret in ["773"] + range(611, 620).map(str) + ["defense_upgrades", "_rival", "\"inside\"", "\"against\"", "scheme_"]:
		same(words.count(secret), 0, "no %s in anything a screen is given" % secret)
	# and what a screen is given is the same whatever is hidden
	var seen := {}
	for power in [10, 90]:
		var run := shopping(5)
		run._rival.team.defense = [power, power, power, power]
		run._rival.team.defense_upgrades = [["SCHEME"], [], [], []] if power == 10 else [[], [], [], []]
		seen[JSON.stringify([run.shop_view(), run.next_rival(), run.season_view()])] = true
	same(seen.size(), 1, "the shop never changes with their defense")
	same(shopping(5).next_rival().keys().map(func(key): return str(key)), ["name", "color", "labels", "offense"], "all you know about a rival")


## Stands in for the run: hides the numbers before every decision, and writes down everything a screen could ask for.
class Spy:
	var run
	var hide: Callable
	var heard := []
	var phase:
		get: return run.phase
	var game:
		get: return run.game
	var name:
		get: return run.name
	var difficulty:
		get: return run.difficulty
	var ending:
		get: return run.ending

	func _init(what, how: Callable) -> void:
		run = what
		hide = how

	func decide(what: String, with := []) -> Dictionary:
		hide.call(run)
		var done: Dictionary = run.decide(what, with)
		heard.append(JSON.stringify(done.events))
		if run.game:
			heard.append(JSON.stringify([run.game.scene(), run.game.hand(), run.game.schemes(), run.game.field_goal(), run.game.piles(), run.game.ready_specials(), run.game.rival]))
		return done

	func heads_view() -> Array: return _hear(run.heads_view())
	func draft_view() -> Dictionary: return _hear(run.draft_view())
	func shop_view() -> Dictionary: return _hear(run.shop_view())
	func season_view() -> Dictionary: return _hear(run.season_view())

	func _hear(what):
		heard.append(JSON.stringify(what))
		return what
