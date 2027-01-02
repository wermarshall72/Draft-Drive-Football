extends RefCounted
## The teams a run meets, and how strong each one is. A rival is made from one row of LEVELS and plays by the player's rules.
## It has no coaches, perks, or shop.

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Teams = preload("res://rules/teams.gd")
const Dice = preload("res://rules/dice.gd")
const Names = preload("res://rules/rival_names.gd")

## Everything that difficulty changes. Each row is a week: [power more for each of its offense players, on average; the same for its
## defenders; special cards; yards more its schemes stop, all four together].
const LEVELS := {
	"EASY": {
		weeks = [[4, 4, 0, 0], [8, 8, 0, 0], [12, 11, 0, 0], [17, 16, 0, 0], [22, 21, 1, 1], [27, 26, 1, 1], [33, 31, 1, 1], [39, 37, 2, 2], [44, 42, 2, 2], [49, 47, 2, 2]],
		playoffs = [[60, 57, 3, 3], [70, 66, 3, 3], [79, 75, 4, 4]]},
	"STANDARD": {
		weeks = [[14, 14, 0, 0], [18, 17, 0, 0], [23, 22, 1, 0], [29, 28, 1, 1], [35, 33, 2, 1], [42, 40, 2, 2], [49, 47, 3, 2], [56, 53, 3, 3], [63, 60, 4, 3], [69, 66, 4, 4]],
		playoffs = [[79, 75, 5, 5], [89, 85, 5, 6], [98, 93, 6, 7]]},
	"HARD": {
		weeks = [[23, 22, 0, 0], [27, 26, 1, 1], [33, 32, 1, 1], [39, 37, 2, 2], [45, 43, 2, 2], [52, 50, 3, 3], [59, 56, 3, 4], [66, 63, 4, 4], [73, 70, 5, 5], [79, 75, 5, 6]],
		playoffs = [[91, 87, 6, 7], [102, 97, 6, 8], [113, 108, 6, 9]]},
}
const OWN_POWER := 60  # its own type of players, before the row
const OTHER_POWER := 40
const OTHER_CARDS := 2  # how many of the other type special cards can push out, so its own never pass 6 of 8. No row may have more than those 6


## Different teams for a run, never the player's name or color: [{name, color, run_heavy, blitz_heavy}].
static func draw(count: int, name: String, color: String, number: int) -> Array:
	var dice := Dice.new("schedule", number)
	var free := Names.TEAMS.filter(func(one): return one[0].to_lower() != name.to_lower() and one[1].to_lower() != color.trim_prefix("#").to_lower())
	return dice.shuffled(free).slice(0, count).map(func(one):
		return {name = one[0], color = one[1], run_heavy = dice.roll() < 0.5, blitz_heavy = dice.roll() < 0.5})


static func row(difficulty: String, week: int, playoff_round: int) -> Array:
	var level: Dictionary = LEVELS[difficulty]
	return level.playoffs[playoff_round - 1] if playoff_round else level.weeks[mini(week, level.weeks.size()) - 1]


## The team as a match wants it. The same team in the same run is always made the same way, so a stronger row only adds to it.
static func build(who: Dictionary, strength: Array, number: int) -> Dictionary:
	var dice := Dice.new("rival " + who.name, number)
	var own := Rules.FAMILIES.filter(func(family): return Rules.is_run(family) == who.run_heavy)
	var other := Rules.FAMILIES.filter(func(family): return family not in own)
	var made := Teams.make_rival(who.name, who.color, who.run_heavy, who.blitz_heavy, dice.shuffled(Teams.RIVAL_DEFENSE))
	var offense := Rules.FAMILIES.map(func(family): return OWN_POWER if family in own else OTHER_POWER)
	made.team.offense = _stronger(Teams.uneven(offense, dice), strength[0], own + other)
	made.team.defense = _stronger(Teams.uneven(made.team.defense, dice), strength[1], dice.shuffled(Rules.FAMILIES))
	made.team.cards = _deck(strength[2], own, other, dice)
	made.team.defense_upgrades = [[], [], [], []]
	var schemes := dice.shuffled(Rules.FAMILIES)
	for i in strength[3]:
		made.team.defense_upgrades[schemes[i % 4]].append("SCHEME")
	return made


## "each" more power for all four on average, dealt 2 at a time, in order.
static func _stronger(power: Array, each: int, order: Array) -> Array:
	var made := power.duplicate()
	for i in 2 * each:
		made[order[i % 4]] += 2
	return made


## 8 cards, 2 of each play. A special card, always of its own type, takes the place of a plain one: first of the other type.
static func _deck(specials: int, own: Array, other: Array, dice) -> Array:
	var deck := [["", ""], ["", ""], ["", ""], ["", ""]]
	for i in specials:
		var family: int = own[i % 2]
		if i < OTHER_CARDS:
			deck[other[i]].pop_back()
			deck[family].append("")
		deck[family][deck[family].find("")] = Perks.TABLE[Perks.CARD].keys()[dice.between(0, Perks.TABLE[Perks.CARD].size() - 1)]
	return Teams.make(deck, [], []).cards


## All of a rival that a screen may show. Its defenders and schemes are secret.
static func shown(rival: Dictionary) -> Dictionary:
	return {name = rival.name, color = rival.color, labels = rival.labels.duplicate(true), offense = rival.team.offense.duplicate()}
