extends RefCounted
## The shop before each match: its offers, and everything done in it. It changes the run's own team, and knows no rival.
##
## A decision returns why it can't be made, or "" once it is done. One that can't be made changes nothing.

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Teams = preload("res://rules/teams.gd")
const Items = preload("res://rules/shop_items.gd")
const Dice = preload("res://rules/dice.gd")

const SECTIONS := ["TEAM", "PLAYBOOK"]
const SIDES := ["offense", "defense"]
const SAVED := ["ap", "day", "week", "playoffs", "slots", "offers", "used", "transfers", "bye", "bye_bought", "next_card"]

var team: Dictionary  # the run's
var ap := 0
var day := 1  # also what Next Day costs
var week := 0
var playoffs := false
var slots := {TEAM = Items.SLOTS, PLAYBOOK = Items.SLOTS}  # open ones, all run
var offers := {TEAM = [], PLAYBOOK = []}  # one a slot: {kind, name, family, side, bought, and a Transfer's "player"}
var used := []  # what is sold once a shop, and was
var transfers := []  # "offense 2": the positions that had theirs
var bye := false  # this week's match will be skipped
var bye_bought := false  # once a run
var next_card := 1  # a card's id is never used again
var _dice: Dice
var _player_dice: Dice


func _init(yours: Dictionary, number: int) -> void:
	team = yours
	next_card = 1 + team.cards.size()
	_dice = Dice.new("shop", number)
	_player_dice = Dice.new("transfers", number)


## The next shop. What was left over stays yours.
func open(which_week: int, in_playoffs: bool) -> void:
	week = which_week
	playoffs = in_playoffs
	ap += Items.NEW_AP
	day = 1
	used = []
	bye = false
	_fill()


# -- decisions -------------------------------------------------------------------------------


## "card" is the id of the one to remove or upgrade. Not picking one is how to cancel: nothing was paid.
func buy(section: String, slot: int, card := -1) -> String:
	var why := why_not(section, slot)
	if why:
		return why
	var offer: Dictionary = offers[section][slot]
	var picked: Array = team.cards.filter(func(one): return one.id == card)
	if offer.kind in Items.PICKS_A_CARD:
		if not picked:
			return "PICK A CARD"
		if offer.kind == "CARD UPGRADE" and picked[0].upgrades:
			return "THAT CARD ALREADY HAS IT"
	ap -= Items.price(offer.kind, offer.name)
	offer.bought = true
	match offer.kind:
		"UPGRADE": team[offer.side + "_upgrades"][offer.family].append(offer.name)
		"SCHEME": team.defense_upgrades[offer.family].append("SCHEME")
		"ASSISTANT": team.assistants.append(offer.name)
		"CHALLENGE": team.challenge = true
		"PLAIN CARD", "SPECIAL CARD":
			team.cards.append({id = next_card, family = offer.family, effect = offer.name, upgrades = []})
			next_card += 1
		"REMOVE ONE CARD": team.cards.erase(picked[0])
		"CARD UPGRADE": picked[0].upgrades.append("WINDOW")
		"BYE WEEK":
			bye = true
			bye_bought = true
		"TRANSFER":
			transfers.append("%s %d" % [offer.side, offer.family])
			team[offer.side + "_upgrades"][offer.family] = _scheme_upgrades(offer)
			Teams.sign(team, offer.side, offer.family, offer.player)
	if offer.kind in Items.PICKS_A_CARD:
		used.append(offer.kind)
	return ""


## Why this offer can't be bought now, or "" when it can (some still need a card picked).
func why_not(section: String, slot: int) -> String:
	if section not in SECTIONS or slot < 0 or slot >= Items.SLOTS + Items.SLOT_COSTS.size():
		return "NOTHING THERE"
	if slot >= slots[section]:
		return "UNLOCK THIS SLOT FIRST"
	var offer: Dictionary = offers[section][slot]
	if offer.bought:
		return "ALREADY BOUGHT"
	if offer.kind == "ASSISTANT" and team.assistants.size() >= Items.MOST_COACHES:
		return "SELL A COACH FIRST"
	if _does_nothing(offer):
		return "HIS STAMINA IS ALREADY GOOD"
	if offer.kind == "REMOVE ONE CARD" and team.cards.size() <= Items.LEAST_CARDS:
		return "A DECK NEEDS %d CARDS" % Items.LEAST_CARDS
	return "" if ap >= Items.price(offer.kind, offer.name) else "NOT ENOUGH AP"


func unlock_slot(section: String) -> String:
	if section not in SECTIONS or slot_price(section) == 0:
		return "NO MORE SLOTS"
	if ap < slot_price(section):
		return "NOT ENOUGH AP"
	ap -= slot_price(section)
	slots[section] += 1
	_draw(section)
	return ""


func next_day() -> String:
	if ap < day:
		return "NOT ENOUGH AP"
	ap -= day
	day += 1
	_fill()
	return ""


func sell(coach: String) -> String:
	if coach not in team.assistants:
		return "YOU DON'T HAVE THAT COACH"
	team.assistants.erase(coach)
	ap += sell_price(coach)
	return ""


# -- what a screen may show ------------------------------------------------------------------


static func sell_price(coach: String) -> int:
	return Items.price("ASSISTANT", coach) / 2


func slot_price(section: String) -> int:  # 0 when they are all open
	var opened: int = slots[section] - Items.SLOTS
	return Items.SLOT_COSTS[opened] if opened < Items.SLOT_COSTS.size() else 0


## The whole shop but the season around it. Each offer has its words, price, and "why" it can't be bought, or "".
func view() -> Dictionary:
	var made := {ap = ap, week = week, playoffs = playoffs, day = day, next_day_price = day, bye = bye, sections = {}, players = players(), coaches = [],
		cards = team.cards.duplicate(true), challenge = team.challenge, most_coaches = Items.MOST_COACHES}
	for section in SECTIONS:
		made.sections[section] = {offers = range(slots[section]).map(func(slot): return _shown(section, slot)), unlock_price = slot_price(section),
			locked = Items.SLOTS + Items.SLOT_COSTS.size() - slots[section]}
	for name in team.assistants:
		made.coaches.append({name = name, when = Perks.when(Perks.ASSISTANT, name), line = Perks.line(Perks.ASSISTANT, name), sell = sell_price(name)})
	return made


## Your eight, offense first.
func players() -> Array:
	var all := []
	for side in SIDES:
		all += Rules.FAMILIES.map(func(family): return _player(side, family))
	return all


## A player as he is now: his stats, his power with everything counted, and what was bought for him.
func _player(side: String, family: int) -> Dictionary:
	return Teams.player_at(team, side, family).merged({side = side, family = family, position = _position(side, family), now = Teams.power(team, side, family),
		upgrades = _counted(side, team[side + "_upgrades"][family])})


func _shown(section: String, slot: int) -> Dictionary:
	var offer: Dictionary = offers[section][slot].duplicate(true)
	offer.merge({price = Items.price(offer.kind, offer.name), rarity = Items.RARITIES[Items.rarity(offer.kind, offer.name)], why = why_not(section, slot),
		picks_a_card = offer.kind in Items.PICKS_A_CARD, when = "", title = offer.kind, line = Items.LINES.get(offer.kind, "")})
	match offer.kind:
		"UPGRADE":
			offer.title = _position(offer.side, offer.family)
			offer.line = Perks.line(_upgrade_kind(offer.side), offer.name)
		"SCHEME":
			offer.title = Rules.NAMES[offer.family] + " D"
			offer.line = Perks.line(Perks.DEFENDER, "SCHEME")
		"ASSISTANT":
			offer.merge({title = offer.name, when = Perks.when(Perks.ASSISTANT, offer.name), line = Perks.line(Perks.ASSISTANT, offer.name)}, true)
		"PLAIN CARD", "SPECIAL CARD":
			offer.title = Rules.NAMES[offer.family]
			offer.line = Perks.line(Perks.CARD, offer.name, offer.family)
		"CARD UPGRADE":
			offer.line = "PICK 1 CARD: " + Perks.line(Perks.CARD_UPGRADE, "WINDOW")
		"TRANSFER":
			offer.merge({title = "%s %s" % [offer.player.perk, _position(offer.side, offer.family)], when = Perks.when(Perks.PERK, offer.player.perk), line = Perks.line(Perks.PERK, offer.player.perk)}, true)
			if not offer.bought:  # the player he replaces, and every upgrade that goes with that player
				offer.replaces = _player(offer.side, offer.family)
				offer.loses = offer.replaces.upgrades.filter(func(one): return one.name != "SCHEME")
	return offer


static func _position(side: String, family: int) -> String:
	return (Rules.LEADS if side == "offense" else Rules.DEFENDERS)[family]


static func _upgrade_kind(side: String) -> String:
	return Perks.PLAYER if side == "offense" else Perks.DEFENDER


## [{name, count, line}]
static func _counted(side: String, upgrades: Array) -> Array:
	var made := []
	for name in Perks.TABLE[_upgrade_kind(side)]:
		if name in upgrades:
			made.append({name = name, count = upgrades.count(name), line = Perks.line(_upgrade_kind(side), name)})
	return made


# -- what is on offer ------------------------------------------------------------------------


func _fill() -> void:
	for section in SECTIONS:
		offers[section] = []
		for i in slots[section]:
			_draw(section)


## TEAM's first slot is always an assistant coach. Any other follows the one rule beside Items.ODDS.
func _draw(section: String) -> void:
	var kinds := {}
	for kind in (["ASSISTANT"] if section == "TEAM" and offers.TEAM.is_empty() else Items.ODDS[section]):
		var all := _choices(section, kind)
		if all:
			kinds[kind] = all
	var kind: String = kinds.keys()[_dice.weighted(kinds.keys().map(func(one): return Items.ODDS[section][one]))]
	var offer: Dictionary = kinds[kind][_dice.between(0, kinds[kind].size() - 1)]
	if kind == "TRANSFER":
		var perks := Perks.names(Perks.PERK, offer.side == "defense")
		offer.player = Teams.player(perks[_player_dice.between(0, perks.size() - 1)], offer.side == "defense", _player_dice.shuffled(["power", "stamina", "chance"]).slice(0, 2))
	offers[section].append(offer)


## Everything of one kind that can be offered now: unlocked, not on offer already, and not something that would do nothing.
func _choices(section: String, kind: String) -> Array:
	var sold_out: bool = {"BYE WEEK": bye_bought or playoffs, "CHALLENGE": team.challenge, "REMOVE ONE CARD": kind in used or team.cards.size() <= Items.LEAST_CARDS,
		"CARD UPGRADE": kind in used or team.cards.all(func(card): return card.upgrades)}.get(kind, false)
	var found := []
	for name in Items.TABLE[kind]:
		if sold_out or not Items.unlocked(Items.rarity(kind, name), week, playoffs):
			continue
		for side in (SIDES if kind in ["UPGRADE", "TRANSFER"] else [""]):
			for family in (Rules.FAMILIES if kind in ["UPGRADE", "TRANSFER", "SCHEME", "PLAIN CARD", "SPECIAL CARD"] else [-1]):
				var offer := {kind = kind, name = name, side = side, family = family, bought = false}
				if not _does_nothing(offer) and not offers[section].any(func(one): return _same(one, offer)):
					found.append(offer)
	return found


static func _same(one: Dictionary, other: Dictionary) -> bool:
	return ["kind", "name", "side", "family"].all(func(part): return one[part] == other[part])


## An upgrade of the other side, a coach or position you already have, or stamina for a player who already tires as slowly as anyone can.
func _does_nothing(offer: Dictionary) -> bool:
	match offer.kind:
		"UPGRADE":
			if not Perks.TABLE[_upgrade_kind(offer.side)].has(offer.name):
				return true
			if offer.name != "STAMINA":
				return false
			var with := team.duplicate()
			with[offer.side + "_upgrades"] = team[offer.side + "_upgrades"].duplicate(true)
			with[offer.side + "_upgrades"][offer.family].append("STAMINA")
			return Teams.tires(with, offer.side, offer.family) == Teams.tires(team, offer.side, offer.family)
		"ASSISTANT": return offer.name in team.assistants or offer.name == "IRON LUNGS" and "SAME DEFENSE" in team.heads
		"TRANSFER": return "%s %d" % [offer.side, offer.family] in transfers
	return false


func _scheme_upgrades(offer: Dictionary) -> Array:  # they belong to the scheme, not the player
	return team[offer.side + "_upgrades"][offer.family].filter(func(name): return name == "SCHEME")


# -- saving ----------------------------------------------------------------------------------


func to_save() -> Dictionary:
	var made := {dice = _dice.to_text(), player_dice = _player_dice.to_text()}
	for name in SAVED:
		made[name] = get(name).duplicate(true) if get(name) is Array or get(name) is Dictionary else get(name)
	return made


func from_save(made: Dictionary) -> void:
	for name in SAVED:
		set(name, made[name])
	_dice.from_text(made.dice)
	_player_dice.from_text(made.player_dice)
