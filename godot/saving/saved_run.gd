extends RefCounted
## The one active run on disk: run.json, and run.backup.json, the good save before it (safe_file.gd). A screen makes every decision through
## decide() here, so each is saved.

const Season = preload("res://rules/season.gd")
const SafeFile = preload("res://saving/safe_file.gd")
const Rules = preload("res://rules/play_rules.gd")
const Teams = preload("res://rules/teams.gd")
const Dice = preload("res://rules/dice.gd")

const VERSION := 7  # a change to what is saved adds 1, and a step here that brings an older save up to it
const FILES := ["run.json", "run.backup.json"]
const NEWER := "THIS SAVE IS FROM A NEWER VERSION OF THE GAME"
const FAILED := "THE GAME COULDN'T BE SAVED"
const LARGEST := 1 << 53  # past this JSON rounds a whole number

var run: Season = null


static func folder() -> String:
	return SafeFile.folder()


# -- the run ---------------------------------------------------------------------------------


## A new run in place of any there was. Returns what went wrong, or "".
func start(season: Season) -> String:
	var problem := _clear()
	if problem:
		return problem
	run = season
	return save()


## "loaded", "none", "damaged" (nothing could be loaded; the files were moved aside), or "newer" (left alone).
func load_run() -> String:
	run = null
	var found := FILES.map(_read)
	if found.any(func(one): return one.state == "newer"):
		return "newer"
	for i in FILES.size():
		if found[i].state == "good" and run == null:
			run = found[i].run
		elif found[i].state == "damaged":
			SafeFile.move_aside(FILES[i])
	return "loaded" if run else "damaged" if found.any(func(one): return one.state == "damaged") else "none"


## The run's decide(), then the save. "problem" is what went wrong with the file, or "".
func decide(what: String, with := []) -> Dictionary:
	var done: Dictionary = run.decide(what, with)
	done.problem = "" if done.why else _clear() if run.phase == Season.Phase.OVER else save()
	return done


func quit() -> String:
	run = null
	return _clear()


# -- files -----------------------------------------------------------------------------------


func save() -> String:
	if FILES.any(func(file): return SafeFile.read(file, VERSION, "run").state == "newer"):
		return NEWER
	return "" if SafeFile.write(FILES[0], VERSION, "run", JSON.stringify(run.to_save(), "", false)) else FAILED


## {state: "none", "good", "damaged", or "newer", run}
static func _read(file: String) -> Dictionary:
	var found: Dictionary = SafeFile.read(file, VERSION, "run")
	if found.state != "good":
		return found
	var data: Dictionary = found.data
	if found.version < 3 and not _has_items(data):
		return {state = "damaged"}
	if found.version < 2:
		_to_2(data)
	if found.version < 3:
		_to_3(data)
	if found.version < 4:
		_to_4(data)
	if found.version < 5 and not _to_5(data):
		return {state = "damaged"}
	if found.version < 6:
		_to_6(data)
	if found.version < 7 and not _to_7(data):
		return {state = "damaged"}
	var made := Season.from_save(data)
	return {state = "good", run = made} if made else {state = "damaged"}


## Whether an older save has the parts that the steps below change. If not, it isn't a run at all.
static func _has_items(data: Dictionary) -> bool:
	var upgrades = data.team.get("defense_upgrades") if data.get("team") is Dictionary else null
	var offers = data.shop.get("offers") if data.get("shop") is Dictionary else null
	return upgrades is Array and offers is Dictionary and offers.values().all(func(one): return one is Array)


## Version 2: defenders' stamina upgrades are gone, and plain and special cards are one kind, NEW PLAY.
static func _to_2(data: Dictionary) -> void:
	for one in data.team.defense_upgrades:
		while "STAMINA" in one:
			one.erase("STAMINA")
	for offer in data.shop.offers.values().reduce(func(all, more): return all + more, []):
		if offer.kind in ["PLAIN CARD", "SPECIAL CARD"]:
			offer.kind = "NEW PLAY"
		elif offer.kind == "UPGRADE" and offer.side == "defense" and offer.name == "STAMINA":
			offer.name = "POWER"


## Version 3: turnover upgrades have three sizes, not four. The biggest became the new biggest.
static func _to_3(data: Dictionary) -> void:
	for one in data.team.defense_upgrades:
		for i in one.size():
			one[i] = "TURNOVER 3" if one[i] == "TURNOVER 4" else one[i]
	for offer in data.shop.offers.values().reduce(func(all, more): return all + more, []):
		if offer.name == "TURNOVER 4":
			offer.name = "TURNOVER 3"


## Version 4: a match counts both teams' stats, and a run remembers what its screen was showing. A match already under way counts from here.
static func _to_4(data: Dictionary) -> void:
	data.merge({news = [], last = {}})
	for match_ in [data.get("game"), data.game.get("undo") if data.get("game") is Dictionary else null]:
		if match_ is Dictionary and match_:
			match_["_counts"] = [[0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0]]


const OLD_RATINGS := {GOOD = 60, NORMAL = 50, BAD = 40}
const OLD_MOVES := ["half_bars", "rival_half_bars", "tired_most"]  # what items moved before stamina was a percent


## Version 5: stamina is a number for a player and a percent in a match. In a match already under way the offense keeps what it had left, and every defender
## starts rested: how tired he would be was never saved. False if it isn't a run.
static func _to_5(data: Dictionary) -> bool:
	var shop: Dictionary = data.shop
	var teams := [data.team, data._rival.get("team", {}) if data.get("_rival") is Dictionary else {}]
	if not (data.get("choices") is Array and shop.get("transfers") is Array and teams.all(func(one): return one is Dictionary)):
		return false
	for team in teams:
		for side in ["offense", "defense"]:
			if team.has(side + "_stamina"):
				team[side + "_stamina"] = team[side + "_stamina"].map(_rating)
	for at in shop.transfers:
		data.team[at.split(" ")[0] + "_stamina"][at.split(" ")[1].to_int()] += Teams.TRANSFER_STAMINA
	for who in data.choices:
		who.stamina = _rating(who.stamina)
	for offer in shop.offers.values().reduce(func(all, more): return all + more, []):
		if offer.get("player"):
			offer.player.stamina = _rating(offer.player.stamina) + Teams.TRANSFER_STAMINA
	if data.get("last") is Dictionary:
		for event in data.last.get("events", []):
			if event.has("helpers"):
				event.helpers = event.helpers.filter(_still_moves)
	if data.get("game"):
		_match_to_5(data.game)
		if data.game.get("undo"):
			_match_to_5(data.game.undo)
	return true


static func _rating(word) -> int:
	return OLD_RATINGS.get(word, Rules.RATINGS[1])


static func _still_moves(effect: Dictionary) -> bool:
	return effect.moves not in OLD_MOVES


static func _match_to_5(game: Dictionary) -> void:
	for side in 2:
		var kept: Dictionary = game.teams[side]
		kept.offense_left = kept.half_bars.map(func(half_bars): return half_bars * 12.5)
		kept.defense_left = [100, 100, 100, 100]
		kept.erase("half_bars")
		var scheme: Dictionary = game._schemes[side]
		if scheme:  # its drive goes on: no longer weaker for being used again
			var tired: int = 4 - scheme.bars
			scheme.merge({stops = scheme.stops + tired, same = tired > 0, helpers = scheme.helpers.filter(_still_moves)}, true)


## Version 6: stamina in a match is counted in parts of Rules.FULL, not in percent and a scheme no longer holds its leader's
## numbers. Everyone keeps his share. A leader pays for each play from here on, and nothing for those he has already faced.
static func _to_6(data: Dictionary) -> void:
	if not data.get("game"):
		return
	for game in [data.game, data.game.get("undo")]:
		if game:
			for kept in game.teams:
				for side in ["offense_left", "defense_left"]:
					kept[side] = kept[side].map(func(left): return roundi(left * Rules.FULL / 100.0))
			for i in 2:
				if game._schemes[i]:
					var old: Dictionary = game._schemes[i]
					game._schemes[i] = {family = old.family, stops = old.stops, same = old.same, helpers = old.helpers}


## Version 7: CHALLENGE is a card, sold as a NEW CARD (which NEW PLAY became). A run that owns it gets one. In a match under way, one already used is in the discard
## pile, and one not used yet goes somewhere into the deck.
static func _to_7(data: Dictionary) -> bool:
	if not (data.shop.get("next_card") is int and data.team.get("cards") is Array and data.get("number") is String and data.get("game") is Dictionary and (not data.game or data.game.has("_challenges"))):
		return false
	for offer in data.shop.offers.values().reduce(func(all, more): return all + more, []):
		if offer.kind == "CHALLENGE":
			offer.merge({kind = "NEW CARD", name = "CHALLENGE"}, true)
		elif offer.kind == "NEW PLAY":
			offer.kind = "NEW CARD"
	var owned: bool = data.team.get("challenge", false)
	data.team.erase("challenge")
	if data.get("_rival") is Dictionary and data._rival.get("team") is Dictionary:
		data._rival.team.erase("challenge")
	var id: int = data.shop.next_card
	if owned:
		data.team.cards.append(Teams.special("CHALLENGE", id))
		data.shop.next_card += 1
	if not data.game:
		return true
	var used: bool = data.game._challenges == 0
	data.game.erase("_challenges")
	if not owned:
		return true
	var place: float = Dice.new("challenge", data.number.to_int()).roll()
	for game in [data.game, data.game.get("undo")]:
		if game:
			var yours: Dictionary = game.teams[0]
			if used:
				yours.discard.push_front(id)
				yours.uses[str(id)] = 1
			elif yours.hand:  # before the first drive nothing is dealt yet
				yours.draw.insert(roundi(place * yours.draw.size()), id)
	return true


## The run is over: its files go. A newer version's never do, and a damaged one is only moved aside.
static func _clear() -> String:
	var found := FILES.map(_read)
	if found.any(func(one): return one.state == "newer"):
		return NEWER
	for i in FILES.size():
		if found[i].state == "good":
			DirAccess.remove_absolute(SafeFile.path(FILES[i]))
		elif found[i].state == "damaged":
			SafeFile.move_aside(FILES[i])
	return ""
