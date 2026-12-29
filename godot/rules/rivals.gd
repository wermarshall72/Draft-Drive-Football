extends RefCounted
## The teams a run meets, and how strong each one is. A rival is made from one row of LEVELS and plays by the player's rules.
## It has no coaches, perks, or shop.

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Teams = preload("res://rules/teams.gd")
const Dice = preload("res://rules/dice.gd")
const Names = preload("res://rules/rival_names.gd")

## Everything that difficulty changes. Each row is a week: [+10s of power for its offense, all four players together; the same
## for its defenders; special cards; yards more its schemes stop, all four together]. 0 is an average team.
const LEVELS := {
	"EASY": {
		weeks = [[2, 2, 0, 0], [3, 3, 0, 0], [4, 4, 0, 0], [5, 5, 1, 0], [6, 6, 1, 0], [8, 7, 1, 0], [9, 8, 2, 0], [10, 9, 2, 0], [11, 10, 2, 1], [12, 11, 3, 1]],
		playoffs = [[14, 12, 3, 1], [15, 14, 3, 2], [17, 16, 4, 2]]},
	"STANDARD": {
		weeks = [[5, 5, 0, 0], [6, 6, 0, 0], [8, 7, 1, 0], [9, 9, 1, 0], [11, 10, 2, 1], [12, 11, 2, 1], [13, 12, 3, 2], [15, 13, 3, 2], [16, 15, 4, 3], [18, 16, 4, 3]],
		playoffs = [[20, 18, 5, 4], [21, 19, 5, 5], [23, 21, 6, 6]]},
	"HARD": {
		weeks = [[8, 8, 0, 0], [10, 9, 0, 1], [11, 11, 1, 1], [13, 12, 2, 2], [14, 14, 2, 2], [16, 15, 3, 3], [18, 16, 4, 3], [19, 18, 4, 4], [21, 19, 5, 4], [22, 21, 6, 5]],
		playoffs = [[24, 22, 6, 6], [27, 24, 6, 7], [29, 26, 6, 8]]},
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
	made.team.offense = _dealt(Rules.FAMILIES.map(func(family): return OWN_POWER if family in own else OTHER_POWER), strength[0], own + other)
	made.team.defense = _dealt(made.team.defense, strength[1], dice.shuffled(Rules.FAMILIES))
	made.team.cards = _deck(strength[2], own, other, dice)
	made.team.defense_upgrades = [[], [], [], []]
	var schemes := dice.shuffled(Rules.FAMILIES)
	for i in strength[3]:
		made.team.defense_upgrades[schemes[i % 4]].append("SCHEME")
	return made


## 10 power at a time, in order; taken away from the other end.
static func _dealt(power: Array, tens: int, order: Array) -> Array:
	var made := power.duplicate()
	for i in absi(tens):
		made[order[i % 4 if tens > 0 else 3 - i % 4]] += 10 if tens > 0 else -10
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
