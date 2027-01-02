extends RefCounted
## The teams a match uses. A card is {id, family, effect, and maybe upgrades}: a play, or a special card (Perks.is_play); power lists are in the four plays' order.

const Rules = preload("res://rules/play_rules.gd")
const Dice = preload("res://rules/dice.gd")
const Perks = preload("res://rules/perks.gd")
const Names = preload("res://rules/rival_names.gd")

const RUN_DECK := [["", "", "REPEAT", "WEAR DOWN"], ["", "GROWS", "FRESH LEGS"], ["", "SWITCH"], [""]]
const PASS_DECK := [[""], ["", "SWITCH"], ["", "", "COPIES", "LAST 2:00"], ["", "GROWS", "RED ZONE"]]
const BALANCED_DECK := [["", "", "WEAR DOWN"], ["", "SWITCH"], ["", "", "SWITCH"], ["", "RED ZONE"]]
const TRANSFER_POWER := 8
const TRANSFER_STAMINA := 10  # so 70 at most
const RIVAL_EDGE := 10
const RIVAL_DEFENSE := [70, 60, 40, 30]  # dealt to a rival's four defenders, and never shown
## A rival's players are each a little off a round number, so 2 more power tips about one matchup in five: 10 is a yard, and a yard is whole.
const RIVAL_SPREAD := [-4, -2, 0, 2, 4]


## Everything a team can have, and what an average one has. Power lists, stamina ratings, perks, and upgrades are one for each play, in order.
static func whole(team: Dictionary) -> Dictionary:
	var made := {heads = [], assistants = [], offense_stamina = [50, 50, 50, 50], defense_stamina = [50, 50, 50, 50],
		big_play = [0, 0, 0, 0], takeaways = [0, 0, 0, 0], offense_upgrades = [[], [], [], []], defense_upgrades = [[], [], [], []]}
	made.merge(team, true)
	return made


static func make(deck: Array, offense: Array, defense: Array, offense_perks := ["", "", "", ""], defense_perks := ["", "", "", ""]) -> Dictionary:
	var cards := []
	for family in 4:
		for effect in deck[family]:
			cards.append({id = cards.size() + 1, family = family, effect = effect})
	return {cards = cards, offense = offense, defense = defense, offense_perks = offense_perks, defense_perks = defense_perks}


## A card that isn't a play, for any deck.
static func special(effect: String, id: int) -> Dictionary:
	return {id = id, family = Perks.NO_PLAY, effect = effect, upgrades = []}


# -- a player, and what his team makes of him -------------------------------------------------


## A new player: {perk, power, stamina, chance}. "strong" and "weak" are lists of "power", "stamina", and "chance" (his big
## play, or a defender's takeaways). Anything in neither is normal.
static func player(perk: String, defense: bool, strong: Array, weak := []) -> Dictionary:
	var which := func(stat: String): return 0 if stat in strong else 2 if stat in weak else 1
	return {perk = perk, power = [60, 50, 40][which.call("power")], stamina = Rules.RATINGS[which.call("stamina")], chance = ([2, 0, -2] if defense else [3, 0, -3])[which.call("chance")]}


## A Transfer: two strengths, no weakness, and more power and stamina than any drafted player with the same strengths.
static func transfer(perk: String, defense: bool, strong: Array) -> Dictionary:
	var who := player(perk, defense, strong)
	who.power += TRANSFER_POWER
	who.stamina += TRANSFER_STAMINA
	return who


static func _lists(side: String) -> Array:
	return [["perk", side + "_perks"], ["power", side], ["stamina", side + "_stamina"], ["chance", "big_play" if side == "offense" else "takeaways"]]


static func sign(team: Dictionary, side: String, family: int, who: Dictionary) -> void:
	for one in _lists(side):
		team[one[1]][family] = who[one[0]]


static func player_at(team: Dictionary, side: String, family: int) -> Dictionary:
	var who := {}
	for one in _lists(side):
		who[one[0]] = team[one[1]][family]
	return who


## Every item that could act, as [kind, name], for the player who runs this play or the defender who leads the scheme that stops it.
static func items_on(team: Dictionary, side: String, family: int) -> Array:
	var defense := side == "defense"
	var found := []
	if family >= 0:
		found.append([Perks.PERK, team[side + "_perks"][family]])
		found += team[side + "_upgrades"][family].map(func(name): return [Perks.DEFENDER if defense else Perks.PLAYER, name])
	for one in team.heads.map(func(name): return [Perks.HEAD, name]) + team.assistants.map(func(name): return [Perks.ASSISTANT, name]):
		if Perks.for_defense(one[0], one[1]) == defense:
			found.append(one)
	return found


## What his team makes of his stamina rating: a higher one tires slower, 100 is the most that helps, and Rules.NEVER never tires.
static func rating(team: Dictionary, side: String, family: int) -> int:
	var sums := {}
	for one in items_on(team, side, family):
		for row in Perks.rows(one[0], one[1]):
			if row[0] == "ALWAYS":
				sums[row[2]] = sums.get(row[2], 0) + row[3]
	return Rules.NEVER if sums.has("free") else clampi(team[side + "_stamina"][family] + sums.get("stamina", 0), 0, Rules.MOST_RATING)


# -- whole teams ------------------------------------------------------------------------------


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
	for i in dice.between(0, 3):
		team.cards.append(special("CHALLENGE", team.cards.size() + 1))
	if dice.roll() < 0.3:  # the smallest deck, with any number of plays but none
		var plays: Array = dice.shuffled(team.cards.slice(0, 8))
		team.cards = [plays.pop_back()] + dice.shuffled(plays + team.cards.slice(8)).slice(0, 3)
	team.merge({heads = some.call(Perks.names(Perks.HEAD), 1) + some.call(Perks.names(Perks.HEAD, true), 1),
		assistants = some.call(Perks.TABLE[Perks.ASSISTANT].keys(), 5),
		offense_stamina = each.call(one_of.bind(Rules.RATINGS)), defense_stamina = each.call(one_of.bind(Rules.RATINGS)),
		big_play = each.call(one_of.bind([-3, 0, 3])), takeaways = each.call(one_of.bind([-2, 0, 2])),
		offense_upgrades = each.call(upgrade.call(Perks.PLAYER)), defense_upgrades = each.call(upgrade.call(Perks.DEFENDER))})
	return team


## Who the player meets: a name, a color, two true labels, and a team without perks.
static func rival(number: int) -> Dictionary:
	var dice := Dice.new("rival", number)
	var who: Array = Names.TEAMS[dice.between(0, Names.TEAMS.size() - 1)]
	var run_heavy := dice.roll() < 0.5
	var blitz_heavy := dice.roll() < 0.5
	var made := make_rival(who[0], who[1], run_heavy, blitz_heavy, dice.shuffled(RIVAL_DEFENSE))
	made.team.offense = uneven(made.team.offense, dice)
	made.team.defense = uneven(made.team.defense, dice)
	return made


static func uneven(power: Array, dice) -> Array:
	var by: Array = dice.shuffled(RIVAL_SPREAD)
	return range(4).map(func(i): return power[i] + by[i])


static func make_rival(name: String, color: String, run_heavy: bool, blitz_heavy: bool, defense: Array) -> Dictionary:
	var offense := []
	for power in ([60, 60, 30, 30] if run_heavy else [40, 40, 60, 60]):
		offense.append(power + RIVAL_EDGE)
	return {name = name, color = color, run_heavy = run_heavy, blitz_heavy = blitz_heavy,
		labels = [["RUN HEAVY" if run_heavy else "PASS HEAVY", run_heavy], ["BLITZ HEAVY" if blitz_heavy else "COVERAGE HEAVY", blitz_heavy]],
		team = make(RUN_DECK if run_heavy else PASS_DECK, offense, defense)}
