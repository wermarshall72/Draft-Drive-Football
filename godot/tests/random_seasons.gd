extends SceneTree
## Whole runs with random choices, legal or not: every one ends, no number is ever impossible, and what is refused changes nothing.
## Along the way each run is saved to a real file and loaded, and the loaded ones must then go on exactly like the first.
##     DRAFT_DRIVE_SAVE_FOLDER=folder Godot --headless --path godot --script tests/random_seasons.gd -- seasons first_seed

const Season = preload("res://rules/season.gd")
const SavedRun = preload("res://saving/saved_run.gd")
const Match = preload("res://rules/match.gd")
const Items = preload("res://rules/shop_items.gd")
const Dice = preload("res://rules/dice.gd")
const Any = preload("res://tests/any_season.gd")
const P = Season.Phase

var wrong := 0
var home := OS.get_environment(SavedRun.SafeFile.FOLDER)


func bad(what: String) -> void:
	wrong += 1
	if wrong < 8:
		print("WRONG ", what)


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if not home:
		print("WRONG: say where to save with ", SavedRun.SafeFile.FOLDER)
		return quit(1)
	var endings := {}
	var saves := {}
	var refused := {}
	var steps := 0
	for number in range(int(args[1]), int(args[1]) + int(args[0])):
		OS.set_environment(SavedRun.SafeFile.FOLDER, home.path_join("random-%d" % number))
		var dice := Dice.new("any choice", number)
		var run: Season = Season.begin("OWLS", "2340c4", Season.Rivals.LEVELS.keys()[number % 3], number)
		if number % 2:  # a strong team, so that random choices reach the playoffs too
			run.team.offense_upgrades[number % 4].resize(20)
			run.team.offense_upgrades[number % 4].fill("BIG PLAY")
			for family in 4:
				run.team.offense_upgrades[family].append_array(["POWER", "POWER", "POWER", "POWER"])
				run.team.defense_upgrades[family].append_array(["POWER", "POWER", "POWER", "POWER", "POWER"])
		var copies := []  # loaded runs, each playing along
		var at := 0
		while run.phase != P.OVER and at < 20000:
			at += 1
			var place := _place(run)
			if dice.roll() < {"draft": 0.05, "shop": 0.006, "challenge": 0.05, "match": 0.002}[place] and copies.size() < 4:
				saves[place] = saves.get(place, 0) + 1
				copies.append(_through_a_file(run))
			var choice := Any.pick(run, dice)
			var check: bool = run.phase == P.SHOP and dice.roll() < 0.1
			var before := JSON.stringify(run.to_save()) if check else ""
			var done: Dictionary = run.decide(choice[0], choice[1])
			if done.why:
				refused[done.why] = refused.get(done.why, 0) + 1
				if check and JSON.stringify(run.to_save()) != before:
					bad("run %d: %s refused (%s) but changed something" % [number, choice, done.why])
			for copy in copies:
				if copy.decide(choice[0], choice[1]) != done:
					bad("run %d step %d: a loaded run went another way after %s" % [number, at, choice])
			_sensible(run, number)
		steps += at
		if run.phase != P.OVER:
			bad("run %d never ended" % number)
		for copy in copies:
			if JSON.stringify(copy.to_save()) != JSON.stringify(run.to_save()):
				bad("run %d: a loaded run ended differently" % number)
		endings[run.ending] = endings.get(run.ending, 0) + 1
	print("SEASONS %d random runs, %d decisions, ended %s, saved and loaded in %s, refused %s, wrong: %d" % [int(args[0]), steps, endings, saves, refused, wrong])
	quit(1 if wrong else 0)


func _place(run) -> String:
	if run.phase in [P.HEADS, P.DRAFT]:
		return "draft"
	return "shop" if run.phase == P.SHOP else "challenge" if run.game.can_challenge() else "match"


func _through_a_file(run) -> Season:
	var kept := SavedRun.new()
	kept.run = run
	var problem := kept.save()
	var loaded := SavedRun.new()
	if problem or loaded.load_run() != "loaded" or JSON.stringify(loaded.run.to_save()) != JSON.stringify(run.to_save()):
		bad("a run didn't come back: %s" % problem)
		return run
	return loaded.run


func _sensible(run, number: int) -> void:
	var shop = run.shop
	if shop.ap < 0 or run.team.cards.size() < Items.LEAST_CARDS or not run.team.cards.any(Match.Perks.is_play) or run.team.assistants.size() > Items.MOST_COACHES or shop.day < 1 or shop.slots.values().max() > 6 or run.week > Season.WEEKS or run.record()[1] > Season.LOSSES:
		bad("run %d: %d AP, %d cards, %d coaches, week %d" % [number, shop.ap, run.team.cards.size(), run.team.assistants.size(), run.week])
	if run.phase != P.MATCH:
		return
	var cards: Array = run.game.plays()
	var used: int = run.game.piles().discard.filter(func(card): return card.used).size()
	if run.game.phase in [Match.Phase.OFFENSE, Match.Phase.TWO] and (not cards or run.game.hand().size() != mini(4 if "BIG HAND" in run.team.heads else 3, run.team.cards.size() - used)):
		bad("run %d: a hand of %s" % [number, run.game.hand()])
	for card in cards:
		var chances := [card.big_play, card.turnover, card.miss, card.loss]
		if chances.min() < 0 or chances.reduce(func(a, b): return a + b) > 100 or card.low >= card.high or card.high > card.range_high or card.stamina < 0 or card.stamina > Match.Rules.FULL:
			bad("run %d: %s" % [number, card])
