extends RefCounted
## The teams a match uses. A card is {id, family, effect, and maybe upgrades}; power lists are in the four plays' order.

const Rules = preload("res://rules/play_rules.gd")
const Dice = preload("res://rules/dice.gd")
const Perks = preload("res://rules/perks.gd")
const Names = preload("res://rules/rival_names.gd")

const RUN_DECK := [["", "", "REPEAT", "WEAR DOWN"], ["", "GROWS", "FRESH LEGS"], ["", "SWITCH"], [""]]
const PASS_DECK := [[""], ["", "SWITCH"], ["", "", "COPIES", "LAST 2:00"], ["", "GROWS", "RED ZONE"]]
const BALANCED_DECK := [["", "", "WEAR DOWN"], ["", "SWITCH"], ["", "", "SWITCH"], ["", "RED ZONE"]]
const RIVAL_EDGE := 10
const RIVAL_DEFENSE := [70, 60, 40, 30]  # dealt to a rival's four defenders, and never shown


## Everything a team can have, and what an average one has. Power lists, stamina, perks, and upgrades are one for each play, in order.
static func whole(team: Dictionary) -> Dictionary:
	var made := {heads = [], assistants = [], challenge = false, offense_stamina = ["NORMAL", "NORMAL", "NORMAL", "NORMAL"], defense_stamina = ["NORMAL", "NORMAL", "NORMAL", "NORMAL"],
		big_play = [0, 0, 0, 0], takeaways = [0, 0, 0, 0], offense_upgrades = [[], [], [], []], defense_upgrades = [[], [], [], []]}
	made.merge(team, true)
	return made


static func make(deck: Array, offense: Array, defense: Array, offense_perks := ["", "", "", ""], defense_perks := ["", "", "", ""]) -> Dictionary:
	var cards := []
	for family in 4:
		for effect in deck[family]:
			cards.append({id = cards.size() + 1, family = family, effect = effect})
	return {cards = cards, offense = offense, defense = defense, offense_perks = offense_perks, defense_perks = defense_perks}


## The player's: the BALANCED deck, everyone average, and a perk each.
static func balanced(with_perks := true) -> Dictionary:
	if not with_perks:
		return make(BALANCED_DECK, [50, 50, 50, 50], [50, 50, 50, 50])
	return make(BALANCED_DECK, [50, 50, 50, 50], [50, 50, 50, 50],
		["IRON MAN", "HOME RUN", "CLUTCH", "WILD CARD"], ["LAST STAND", "BRUISER", "SHAPESHIFTER", "BALL HAWK"])


## Anything a team can have, at random.
static func random(dice) -> Dictionary:
	var some := func(names: Array, count: int): return dice.shuffled(names).slice(0, count)
	var one_of := func(options: Array): return options[dice.between(0, options.size() - 1)]
	var each := func(what: Callable): return Rules.FAMILIES.map(func(_family): return what.call())
	var upgrade := func(kind: String): return func(): return some.call(Perks.TABLE[kind].keys(), 1 if dice.roll() < 0.4 else 0)
	var team := make([[""], [""], [""], [""]], each.call(one_of.bind([40, 50, 60])), each.call(one_of.bind([40, 50, 60])),
		some.call(Perks.names(Perks.PERK), 4), some.call(Perks.names(Perks.PERK, true), 4))
	team.cards = balanced().cards
	for card in team.cards:
		card.effect = one_of.call(Perks.TABLE[Perks.CARD].keys()) if dice.roll() < 0.5 else ""
		card.upgrades = ["WINDOW"] if dice.roll() < 0.2 else []
	team.merge({heads = some.call(Perks.names(Perks.HEAD), 1) + some.call(Perks.names(Perks.HEAD, true), 1),
		assistants = some.call(Perks.TABLE[Perks.ASSISTANT].keys(), 5), challenge = dice.roll() < 0.7,
		offense_stamina = each.call(one_of.bind(Rules.STAMINA)), defense_stamina = each.call(one_of.bind(Rules.STAMINA)),
		big_play = each.call(one_of.bind([-3, 0, 3])), takeaways = each.call(one_of.bind([-2, 0, 2])),
		offense_upgrades = each.call(upgrade.call(Perks.PLAYER)), defense_upgrades = each.call(upgrade.call(Perks.DEFENDER))})
	return team


## Who the player meets: a name, a color, two true labels, and a team without perks.
static func rival(number: int) -> Dictionary:
	var dice := Dice.new("rival", number)
	var who: Array = Names.TEAMS[dice.between(0, Names.TEAMS.size() - 1)]
	var run_heavy := dice.roll() < 0.5
	var blitz_heavy := dice.roll() < 0.5
	return make_rival(who[0], who[1], run_heavy, blitz_heavy, dice.shuffled(RIVAL_DEFENSE))


static func make_rival(name: String, color: String, run_heavy: bool, blitz_heavy: bool, defense: Array) -> Dictionary:
	var offense := []
	for power in ([60, 60, 30, 30] if run_heavy else [40, 40, 60, 60]):
		offense.append(power + RIVAL_EDGE)
	return {name = name, color = color, run_heavy = run_heavy, blitz_heavy = blitz_heavy,
		labels = [["RUN HEAVY" if run_heavy else "PASS HEAVY", run_heavy], ["BLITZ HEAVY" if blitz_heavy else "COVERAGE HEAVY", blitz_heavy]],
		team = make(RUN_DECK if run_heavy else PASS_DECK, offense, defense)}
