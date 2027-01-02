extends RefCounted
## The shop before each match: its offers, and everything done in it. It changes the run's own team, and knows no rival.
##
## A decision returns why it can't be made, or "" once it is done. One that can't be made changes nothing.

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Teams = preload("res://rules/teams.gd")
const Items = preload("res://rules/shop_items.gd")
const Dice = preload("res://rules/dice.gd")
const Match = preload("res://rules/match.gd")

const SECTIONS := ["TEAM", "PLAYBOOK"]
const SIDES := ["offense", "defense"]
const STAMINA_SIZES := ["STAMINA", "STAMINA 2", "STAMINA 3", "STAMINA 4"]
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
		if _why_not_card(offer.kind, picked[0]):
			return _why_not_card(offer.kind, picked[0])
	ap -= Items.price(offer.kind)
	offer.bought = true
	match offer.kind:
		"UPGRADE": team[offer.side + "_upgrades"][offer.family].append(offer.name)
		"SCHEME": team.defense_upgrades[offer.family].append("SCHEME")
		"ASSISTANT": team.assistants.append(offer.name)
		"NEW CARD":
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
		return "HE DOESN'T NEED IT"
	if offer.kind == "REMOVE ONE CARD" and team.cards.size() <= Items.LEAST_CARDS:  # of any kind
		return "A DECK NEEDS %d CARDS" % Items.LEAST_CARDS
	return "" if ap >= Items.price(offer.kind) else "NOT ENOUGH AP"


func _why_not_card(kind: String, card: Dictionary) -> String:
	match kind:
		"CARD UPGRADE": return "ONLY A PLAY CAN HAVE IT" if not Perks.is_play(card) else "THAT CARD ALREADY HAS IT" if card.upgrades else ""
		"REMOVE ONE CARD": return "A DECK NEEDS 1 PLAY" if Perks.is_play(card) and team.cards.filter(Perks.is_play).size() == 1 else ""
	return ""


func why_not_unlock(section: String) -> String:
	if section not in SECTIONS or slot_price(section) == 0:
		return "NO MORE SLOTS"
	return "" if ap >= slot_price(section) else "NOT ENOUGH AP"


func why_not_next_day() -> String:
	return "" if ap >= day else "NOT ENOUGH AP"


func unlock_slot(section: String) -> String:
	if why_not_unlock(section):
		return why_not_unlock(section)
	ap -= slot_price(section)
	slots[section] += 1
	_draw(section)
	return ""


func next_day() -> String:
	if why_not_next_day():
		return why_not_next_day()
	ap -= day
	day += 1
	_fill()
	return ""


func sell(coach: String) -> String:
	if coach not in team.assistants:
		return "YOU DON'T HAVE THAT COACH"
	team.assistants.erase(coach)
	ap += sell_price()
	return ""


# -- what a screen may show ------------------------------------------------------------------


static func sell_price() -> int:
	return Items.price("ASSISTANT") / 2


func slot_price(section: String) -> int:  # 0 when they are all open
	var opened: int = slots[section] - Items.SLOTS
	return Items.SLOT_COSTS[opened] if opened < Items.SLOT_COSTS.size() else 0


## The whole shop but the season around it. Each offer has its words, price, and "why" it can't be bought, or "".
func view() -> Dictionary:
	var made := {ap = ap, week = week, playoffs = playoffs, day = day, next_day_price = day, next_day_why = why_not_next_day(), bye = bye, sections = {}, players = players(), coaches = coaches(),
		cards = team.cards.duplicate(true), most_coaches = Items.MOST_COACHES}
	for section in SECTIONS:
		made.sections[section] = {offers = range(slots[section]).map(func(slot): return _shown(section, slot)), locked = Items.SLOT_COSTS.slice(slots[section] - Items.SLOTS),
			unlock_price = slot_price(section), unlock_why = why_not_unlock(section)}
	return made


## Your assistant coaches: [{name, when, line, sell}].
func coaches() -> Array:
	return team.assistants.map(func(name): return {name = name, when = Perks.when(Perks.ASSISTANT, name), line = Perks.line(Perks.ASSISTANT, name), sell = sell_price()})


## Your eight, offense first.
func players() -> Array:
	var all := []
	for side in SIDES:
		all += Rules.FAMILIES.map(func(family): return _player(side, family))
	return all


## A player as he is now: who he is, his perk's line, his power with everything counted, what was bought for him, and his "stats" as they are
## said: [name, words, 1 above or -1 below an average player on your team, how good]. They are his play card's own numbers (Match.usual).
func _player(side: String, family: int) -> Dictionary:
	return _shown_player(team, side, family)


static func _shown_player(yours: Dictionary, side: String, family: int) -> Dictionary:
	var who := Teams.player_at(yours, side, family)
	var average := _with_player(yours, side, family, Teams.player("", side == "defense", []))
	average[side + "_upgrades"][family] = []
	var now := Match.usual(yours, side, family)
	return who.merged({side = side, family = family, position = position(side, family), now = now.power, when = Perks.when(Perks.PERK, who.perk),
		line = Perks.line(Perks.PERK, who.perk), upgrades = _counted(side, yours[side + "_upgrades"][family]), summed = Perks.summed(_upgrade_kind(side), yours[side + "_upgrades"][family]), stats = _said(side == "defense", now, Match.usual(average, side, family))})


static func _with_player(yours: Dictionary, side: String, family: int, who: Dictionary) -> Dictionary:
	var other := yours.duplicate(true)
	Teams.sign(other, side, family, who)
	return other


static func _said(defense: bool, now: Dictionary, average: Dictionary) -> Array:
	var tires := func(rating: int): return Rules.MOST_RATING + 1 if rating == Rules.NEVER else rating
	var made := [["POWER", str(now.power), now.power, average.power], ["TURNOVER" if defense else "BIG PLAY", "%d%%" % now.chance, now.chance, average.chance],
		["STAMINA", Rules.rating_words(now.stamina), tires.call(now.stamina), tires.call(average.stamina)]]
	return made.map(func(one): return [one[0], one[1], signi(one[2] - one[3]), one[2]])


## Someone as he would be on your team, in this position.
func player_as(side: String, family: int, who: Dictionary) -> Dictionary:
	return _shown_player(_with_player(team, side, family, who), side, family)


## The player an upgrade or Transfer is for, as he would be with it, or {}. The same rules buy it, in a copy.
func player_after(section: String, slot: int) -> Dictionary:
	var offer: Dictionary = offers[section][slot]
	if offer.kind not in ["UPGRADE", "TRANSFER"] or offer.bought:
		return {}
	var copy: RefCounted = get_script().new(team.duplicate(true), 0)
	copy.from_save(to_save())
	copy.ap = Items.price(offer.kind)
	return {} if copy.buy(section, slot) else copy._player(offer.side, offer.family)


## Every card you own: your plays [{family, name, perk (his who runs it), cards: [{ids, effect, line, upgraded, upgrade, count, why}]}], equal cards together, your
## "specials" (the same, for cards that aren't plays), and your schemes. "kind" is the offer a card is being picked for: then "why" says why not this one.
func playbook(kind := "") -> Dictionary:
	var plays := Rules.FAMILIES.map(func(family): return {family = family, name = Rules.NAMES[family], perk = team.offense_perks[family], cards = []})
	var specials := []
	for card in team.cards:
		var kept: Array = plays[card.family].cards if Perks.is_play(card) else specials
		var same: Array = kept.filter(func(one): return one.effect == card.effect and one.upgraded == card.upgrades.size())
		if not same:
			same = [{ids = [], effect = card.effect, when = Perks.when(Perks.card_kind(card.effect), card.effect), line = Perks.line(Perks.card_kind(card.effect), card.effect, card.family), count = 0, upgraded = card.upgrades.size(), upgrade = Perks.line(Perks.CARD_UPGRADE, "WINDOW") if card.upgrades else "", why = _why_not_card(kind, card)}]
			kept.append(same[0])
		same[0].ids.append(card.id)
		same[0].count += 1
	return {plays = plays, specials = specials, count = team.cards.size(), schemes = Rules.FAMILIES.map(func(family):
		return {family = family, name = Rules.NAMES[family] + " D", line = line("SCHEME"), count = team.defense_upgrades[family].count("SCHEME")})}


func _shown(section: String, slot: int) -> Dictionary:
	var offer: Dictionary = offers[section][slot].duplicate(true)
	offer.merge({price = Items.price(offer.kind), rarity = Items.RARITIES[Items.rarity(offer.kind, offer.name)], why = why_not(section, slot),
		picks_a_card = offer.kind in Items.PICKS_A_CARD, when = "", title = offer.kind, line = line(offer.kind, offer.name, offer.side, offer.family)})
	match offer.kind:
		"UPGRADE": offer.title = position(offer.side, offer.family)
		"SCHEME": offer.title = Rules.NAMES[offer.family] + " D"
		"ASSISTANT": offer.merge({title = offer.name, when = Perks.when(Perks.ASSISTANT, offer.name)}, true)
		"NEW CARD":
			offer.special = Perks.is_special(offer.name)
			offer.merge({title = offer.name, when = Perks.when(Perks.SPECIAL, offer.name)} if offer.special else {title = Rules.NAMES[offer.family]}, true)
		"TRANSFER":
			offer.merge({title = "%s %s" % [offer.player.perk, position(offer.side, offer.family)], when = Perks.when(Perks.PERK, offer.player.perk), line = Perks.line(Perks.PERK, offer.player.perk)}, true)
			if not offer.bought:  # the player he replaces, and every upgrade that goes with that player
				offer.replaces = _player(offer.side, offer.family)
				offer.loses = offer.replaces.upgrades.filter(func(one): return one.name != "SCHEME")
	return offer


## The one line of anything the shop sells. A Transfer's own is his perk's.
static func line(kind: String, name := "", side := "offense", family := 0) -> String:
	match kind:
		"UPGRADE": return Perks.line(_upgrade_kind(side), name)
		"SCHEME": return Perks.line(Perks.DEFENDER, "SCHEME")
		"ASSISTANT": return Perks.line(Perks.ASSISTANT, name)
		"NEW CARD": return Perks.line(Perks.card_kind(name), name, family)
		"CARD UPGRADE": return "PICK 1 CARD: " + Perks.line(Perks.CARD_UPGRADE, "WINDOW")
	return Items.LINES[kind]


static func position(side: String, family: int) -> String:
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


## TEAM's first slot is always an assistant coach, unless you own every one that is unlocked. Any other follows the one rule beside
## Items.ODDS.
func _draw(section: String) -> void:
	var kinds := {}
	var coach: bool = section == "TEAM" and offers.TEAM.is_empty() and not _choices(section, "ASSISTANT").is_empty()
	for kind in (["ASSISTANT"] if coach else Items.ODDS[section]):
		var all := _choices(section, kind)
		if all:
			kinds[kind] = all
	var kind: String = kinds.keys()[_dice.weighted(kinds.keys().map(func(one): return Items.ODDS[section][one]))]
	var offer: Dictionary = kinds[kind][_dice.weighted(_weights(kinds[kind]))]
	if kind == "TRANSFER":
		var perks := Perks.names(Perks.PERK, offer.side == "defense")
		offer.player = Teams.transfer(perks[_player_dice.between(0, perks.size() - 1)], offer.side == "defense", _player_dice.shuffled(["power", "stamina", "chance"]).slice(0, 2))
	offers[section].append(offer)


## Every rarity among these is equally likely, and so is everything of one rarity. A special card is there once, not once for each play, so it counts for four.
func _weights(all: Array) -> Array:
	var parts := all.map(func(one): return float(Rules.FAMILIES.size()) if Perks.is_special(one.name) else 1.0)
	var sums := {}
	for i in all.size():
		var rarity := Items.rarity(all[i].kind, all[i].name)
		sums[rarity] = sums.get(rarity, 0.0) + parts[i]
	return range(all.size()).map(func(i): return parts[i] / sums[Items.rarity(all[i].kind, all[i].name)])


## Everything of one kind that can be offered now: unlocked, not on offer already, and not something that would do nothing.
func _choices(section: String, kind: String) -> Array:
	var sold_out: bool = {"BYE WEEK": bye_bought or playoffs, "REMOVE ONE CARD": kind in used or team.cards.size() <= Items.LEAST_CARDS,
		"CARD UPGRADE": kind in used or team.cards.all(func(card): return _why_not_card(kind, card) != "")}.get(kind, false)
	var found := []
	for name in Items.TABLE[kind]:
		if sold_out or not Items.unlocked(Items.rarity(kind, name), week, playoffs):
			continue
		for side in (SIDES if kind in ["UPGRADE", "TRANSFER"] else [""]):
			for family in (Rules.FAMILIES if kind in ["UPGRADE", "TRANSFER", "SCHEME", "NEW CARD"] and not Perks.is_special(name) else [-1]):
				var offer := {kind = kind, name = name, side = side, family = family, bought = false}
				if not _does_nothing(offer) and not offers[section].any(func(one): return _same(one, offer)):
					found.append(offer)
	return found


static func _same(one: Dictionary, other: Dictionary) -> bool:
	return ["kind", "name", "side", "family"].all(func(part): return one[part] == other[part])


## An upgrade of the other side, a coach or position you already have, or stamina that helps a player no more than a smaller size would.
func _does_nothing(offer: Dictionary) -> bool:
	match offer.kind:
		"UPGRADE":
			if not Perks.TABLE[_upgrade_kind(offer.side)].has(offer.name):
				return true
			return offer.name.begins_with("STAMINA") and not _saves_more(offer.side, offer.family, offer.name)
		"ASSISTANT": return offer.name in team.assistants
		"TRANSFER": return "%s %d" % [offer.side, offer.family] in transfers
	return false


## Whether this size makes him tire slower than he does now, and than the next smaller size would.
func _saves_more(side: String, family: int, size: String) -> bool:
	var now := Teams.rating(team, side, family)
	var with := func(which: String): return mini(Rules.MOST_RATING, now + Perks.rows(_upgrade_kind(side), which)[0][3])
	var at := STAMINA_SIZES.find(size)
	return now != Rules.NEVER and with.call(size) > (with.call(STAMINA_SIZES[at - 1]) if at else now)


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
