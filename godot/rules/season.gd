extends RefCounted
## One run, from picking coaches to CHAMPION, FIRED, or ELIMINATED. No screen and no files here.
##
## Ask "phase" what is needed next, then call decide() with the decision's name; the match's own are among them. The "what a
## screen may show" functions hold everything a screen needs and nothing secret: never the rival's defenders or schemes.

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Teams = preload("res://rules/teams.gd")
const Match = preload("res://rules/match.gd")
const Rivals = preload("res://rules/rivals.gd")
const Shop = preload("res://rules/shop.gd")
const Items = preload("res://rules/shop_items.gd")
const Dice = preload("res://rules/dice.gd")

## HEADS: pick_heads. DRAFT: draft. SHOP: buy, sell, unlock_slot, next_day, leave_shop. MATCH: the match's decisions, then finish_match.
enum Phase { HEADS, DRAFT, SHOP, MATCH, OVER }

const WEEKS := 10  # the season's length: nothing else says it
const RESERVES := 10  # teams that only the playoffs can bring
const LOSSES := 3  # and you are fired
const CHOICES := 3  # head coaches a side, and players a pick
const ROUNDS := ["QUARTERFINAL", "SEMIFINAL", "CHAMPIONSHIP"]
const BRACKET := [[1, 8], [4, 5], [3, 6], [2, 7]]
const BETTER_SEED := 0.6  # how often it wins a game that isn't yours
const STATS := ["power", "stamina", "chance"]
const DECISIONS := {  # when, and with how many things, least and most
	"pick_heads": [Phase.HEADS, 2, 2], "draft": [Phase.DRAFT, 1, 1], "sell": [Phase.SHOP, 1, 1], "unlock_slot": [Phase.SHOP, 1, 1], "next_day": [Phase.SHOP, 0, 0],
	"buy": [Phase.SHOP, 2, 3], "leave_shop": [Phase.SHOP, 0, 0], "finish_match": [Phase.MATCH, 0, 0],
}
const NEWS := ["BYE", "BRACKET"]
const SAVED := ["news", "last", "name", "color", "difficulty", "phase", "team", "heads", "choices", "teams", "week", "playoff_round", "history", "field", "bracket", "ending", "_rival"]

var number := 0  # what every die of the run comes from
var name := ""
var color := ""
var difficulty := "STANDARD"
var phase := Phase.HEADS
var team := {}
var heads := []  # the coaches offered: offense, then defense
var choices := []  # the players offered at this pick
var teams := []  # who you meet each week, then the reserves
var week := 0
var playoff_round := 0  # 1 to 3
var history := []  # {week, playoff_round, rival, color, score, result ("WIN", "LOSS", or "BYE")}
var field := []  # the playoffs' eight teams, best seed first
var bracket := []  # each round's games: [seed, seed, the winner's seed or 0]
var ending := ""
var news := []  # of NEWS: what a screen shows before this shop, the first first
var last := {}  # the match's last decision, while what it led to is still on the screen: {what, with, events, and maybe read (how many of its panels were answered)}
var shop: Shop
var game: Match  # while there is one
var _rival := {}  # the next one, whole


## "run_number" makes the whole run: the same one and the same choices give the same season.
static func begin(team_name: String, team_color: String, how_hard: String, run_number: int) -> RefCounted:
	assert(Rivals.LEVELS.has(how_hard))
	var made: RefCounted = new()
	made.number = run_number
	made.name = team_name
	made.color = team_color
	made.difficulty = how_hard
	made.team = Teams.whole(Teams.make([["", ""], ["", ""], ["", ""], ["", ""]], [50, 50, 50, 50], [50, 50, 50, 50])).duplicate(true)
	for card in made.team.cards:
		card.upgrades = []
	var dice := Dice.new("heads", run_number)
	made.heads = [false, true].map(func(defense): return dice.shuffled(Perks.names(Perks.HEAD, defense)).slice(0, CHOICES))
	made.teams = Rivals.draw(WEEKS + RESERVES, team_name, team_color, run_number)
	made.shop = Shop.new(made.team, run_number)
	return made


## Any decision, by name: {why (it can't be made, and nothing changed) or "", events (a match's)}.
func decide(what: String, with := []) -> Dictionary:
	if what == "seen":
		return {why = "" if _seen(with == [true]) else "NOT NOW", events = []}
	if phase == Phase.MATCH and game.may(what, with):
		var events = game.callv(what, with)
		last = {what = what, with = with, events = events if events is Array else []}
		return {why = "", events = last.events}
	var rule: Array = DECISIONS.get(what, [])
	if not rule or phase != rule[0] or with.size() < rule[1] or with.size() > rule[2]:
		return {why = "NOT NOW", events = []}
	return {why = callv(what, with), events = []}


## What a match's last decision led to, or the first piece of news, has been read, or part of it when there is "more". It changes
## nothing but what a screen shows next.
func _seen(more: bool) -> bool:
	if phase == Phase.SHOP and news:
		news.pop_front()
		return true
	var had := not last.is_empty()
	if had and more:
		last.read = last.get("read", 0) + 1
	else:
		last = {}
	return phase == Phase.MATCH and had


# -- before the season -----------------------------------------------------------------------


func pick_heads(offense: String, defense: String) -> String:
	if offense not in heads[0] or defense not in heads[1]:
		return "NOT ONE OF THE COACHES OFFERED"
	team.heads.assign([offense, defense])
	phase = Phase.DRAFT
	_next_pick()
	return ""


func draft(index: int) -> String:
	if index < 0 or index >= choices.size():
		return "NOT ONE OF THE PLAYERS OFFERED"
	var at := _pick()
	Teams.sign(team, at.side, at.family, choices[index])
	choices = []
	if _pick().is_empty():
		_open_shop()
	else:
		_next_pick()
	return ""


## The first position without a drafted player: {number (1 to 8), side, family}, or {} when all have one.
func _pick() -> Dictionary:
	for side in Shop.SIDES:
		var family: int = team[side + "_perks"].find("")
		if family >= 0:
			return {number = family + 1 + 4 * Shop.SIDES.find(side), side = side, family = family}
	return {}


## Three perks nobody on the team has, each with another strength, and a weakness in one of the other two stats.
func _next_pick() -> void:
	var at := _pick()
	var dice := Dice.new("draft %d" % at.number, number)
	var defense: bool = at.side == "defense"
	var perks: Array = dice.shuffled(Perks.names(Perks.PERK, defense).filter(func(perk): return perk not in team[at.side + "_perks"]))
	var strong: Array = dice.shuffled(STATS)
	choices = range(CHOICES).map(func(i):
		var weak: Array = STATS.filter(func(stat): return stat != strong[i])
		return Teams.player(perks[i], defense, [strong[i]], [weak[dice.between(0, 1)]]))


# -- the shop --------------------------------------------------------------------------------


func buy(section: String, slot: int, card := -1) -> String:
	return shop.buy(section, slot, card)


func sell(coach: String) -> String:
	return shop.sell(coach)


func unlock_slot(section: String) -> String:
	return shop.unlock_slot(section)


func next_day() -> String:
	return shop.next_day()


## On to the match, or past it with a Bye Week.
func leave_shop() -> String:
	news = []
	if shop.bye:
		_remember([0, 0], "BYE")
		news = ["BYE"]
		_go_on()
		return ""
	game = Match.new(team, _rival, Dice.number_from("match %d %d %d" % [number, week, playoff_round]))
	phase = Phase.MATCH
	return ""


## The next week's shop, or the next round's.
func _open_shop() -> void:
	if week < WEEKS:
		week += 1
	else:
		playoff_round += 1
		news.append("BRACKET")
	phase = Phase.SHOP
	_rival = Rivals.build(teams[week - 1] if not playoff_round else field[_next_seed() - 1], Rivals.row(difficulty, week, playoff_round), number)
	shop.open(week, playoff_round > 0)


# -- the season ------------------------------------------------------------------------------


func finish_match() -> String:
	if game.phase != Match.Phase.OVER:
		return "THE MATCH ISN'T OVER"
	var won: bool = game.score[Match.YOU] > game.score[Match.RIVAL]
	_remember(game.score.duplicate(), "WIN" if won else "LOSS")
	game = null
	last = {}
	if playoff_round:
		_finish_round(won)
		if not won or playoff_round == ROUNDS.size():
			_end("CHAMPION" if won else "ELIMINATED")
			return ""
	_go_on()
	return ""


func _remember(score: Array, result: String) -> void:
	history.append({week = week, playoff_round = playoff_round, rival = _rival.name, color = _rival.color, score = score, result = result})


func _go_on() -> void:
	if not playoff_round:
		if record()[1] >= LOSSES:
			_end("FIRED")
			return
		if week == WEEKS:
			_seed_playoffs()
	_open_shop()


func _end(how: String) -> void:
	ending = how
	phase = Phase.OVER


# -- the playoffs ----------------------------------------------------------------------------


func your_seed() -> int:
	return record()[1] + 1


## You are seeded by your losses. The other seven are teams you met this season and reserves, all equally likely.
func _seed_playoffs() -> void:
	var met := history.filter(func(one): return one.result != "BYE").map(func(one): return one.rival)
	var pool := teams.filter(func(one): return one.name in met or teams.find(one) >= WEEKS)
	field = Dice.new("field", number).shuffled(pool).slice(0, 7)
	field.insert(your_seed() - 1, {name = name, color = color})
	bracket = [BRACKET.map(func(pair): return pair + [0])]


func _next_seed() -> int:  # who you play this round
	for one in bracket[-1]:
		if your_seed() in one:
			return one[1] if one[0] == your_seed() else one[0]
	return 0


## Your game is played, so the round's others are too. Winners meet in the order the bracket is drawn.
func _finish_round(won: bool) -> void:
	var dice := Dice.new("round %d" % playoff_round, number)
	var foe := _next_seed()
	for one in bracket[-1]:
		var better := mini(one[0], one[1])
		one[2] = (your_seed() if won else foe) if your_seed() in one else better if dice.roll() < BETTER_SEED else one[0] + one[1] - better
	var through: Array = bracket[-1].map(func(one): return one[2])
	if through.size() > 1:
		bracket.append(range(0, through.size(), 2).map(func(i): return [through[i], through[i + 1], 0]))


# -- what a screen may show ------------------------------------------------------------------


func record() -> Array:  # [wins, losses] of the season's weeks
	var weeks := history.filter(func(one): return one.playoff_round == 0).map(func(one): return one.result)
	return [weeks.count("WIN"), weeks.count("LOSS")]


## [three for your offense, three for your defense], each {name, when, line}.
func heads_view() -> Array:
	return heads.map(func(side): return side.map(func(coach): return {name = coach, when = Perks.when(Perks.HEAD, coach), line = Perks.line(Perks.HEAD, coach)}))


func your_heads() -> Array:
	return team.heads.map(func(coach): return {name = coach, when = Perks.when(Perks.HEAD, coach), line = Perks.line(Perks.HEAD, coach)})


## This pick: {number, side, family, position, choices (three players, as in players())}, your two coaches, and who you have so far.
func draft_view() -> Dictionary:
	var at := _pick()
	if phase != Phase.DRAFT:
		return {}
	return at.merged({position = Shop.position(at.side, at.family), team = shop.players().filter(func(one): return one.perk), heads = your_heads(),
		choices = range(choices.size()).map(func(i): return shop.player_as(at.side, at.family, choices[i]))})


## The shop, with the season around it.
func shop_view() -> Dictionary:
	if phase != Phase.SHOP:
		return {}
	var unlocking := Items.UNLOCKS.find(week) if not playoff_round else -1
	return shop.view().merged({rival = next_rival(), heads = team.heads.duplicate(), season = season_view(), unlocked = Items.RARITIES[unlocking] if unlocking > 0 else ""})


## Everyone you have: {heads, players, coaches}.
func team_view() -> Dictionary:
	return {heads = your_heads(), players = shop.players(), coaches = shop.coaches()}


## Your deck and schemes; in a match, "left" says how many of each card are still to be drawn.
func playbook_view() -> Dictionary:
	return shop.playbook(game.left_to_draw() if game and game.phase in [Match.Phase.OFFENSE, Match.Phase.TWO] else null)


## The match just played, or a Bye Week: {season (with it counted), rival, score, result ("WIN", "LOSS", or "BYE"), stats, next}. "next" is what
## comes after: {phase, week, playoff_round, round_name, ending}.
func result_view() -> Dictionary:
	if phase == Phase.SHOP and history and history[-1].result == "BYE":
		return _result(self, [])
	if phase != Phase.MATCH or game.phase != Match.Phase.OVER:
		return {}
	var after: RefCounted = from_save(to_save())  # the same rules decide it, so nothing about it is worked out twice
	after.decide("finish_match")
	return _result(after, game.stats())


func _result(after: RefCounted, stats: Array) -> Dictionary:
	var done: Dictionary = after.history[-1]
	var seen: Dictionary = after.season_view()
	var coming := {phase = after.phase, week = seen.week, playoff_round = seen.playoff_round, round_name = seen.round_name, ending = seen.ending}
	seen.merge({week = done.week, playoff_round = done.playoff_round, round_name = ROUNDS[done.playoff_round - 1] if done.playoff_round else ""}, true)
	return {season = seen, rival = {name = done.rival, color = done.color}, score = done.score, result = done.result, stats = stats, next = coming}


## {name, color, labels, offense (its four players' power)}. Nothing about its defense but the label.
func next_rival() -> Dictionary:
	return Rivals.shown(_rival) if _rival and phase in [Phase.SHOP, Phase.MATCH] else {}


## {name, color, week, weeks, playoff_round, round_name, record, losses_left, history, ending, bracket}
func season_view() -> Dictionary:
	return {name = name, color = color, difficulty = difficulty, week = week, weeks = WEEKS, playoff_round = playoff_round, round_name = ROUNDS[playoff_round - 1] if playoff_round else "", record = record(),
		losses_left = LOSSES - record()[1], history = history.duplicate(true), ending = ending, bracket = bracket_view()}


## Each round's games: [{seed, name, color, you, won}, the other one]. "won" is false until it is played.
func bracket_view() -> Array:
	return bracket.map(func(games): return games.map(func(one): return one.slice(0, 2).map(func(place):
		return {seed = place, name = field[place - 1].name, color = field[place - 1].color, you = place == your_seed(), won = one[2] == place})))


# -- saving ----------------------------------------------------------------------------------


## The whole run as plain lists, words, and whole numbers. It holds the rival's secrets, so it is only for the file.
func to_save() -> Dictionary:
	var made := {number = str(number), shop = shop.to_save(), game = game.to_save() if game else {}}
	for one in SAVED:
		made[one] = get(one).duplicate(true) if get(one) is Array or get(one) is Dictionary else get(one)
	return made


## The run as it was, or null if this isn't one that these rules can carry on with.
static func from_save(made: Dictionary) -> RefCounted:
	var run: RefCounted = new()
	for one in SAVED:
		if typeof(made.get(one)) != typeof(run.get(one)):
			return null
	if not (made.get("number") is String and made.get("shop") is Dictionary and made.get("game") is Dictionary and Shop.SAVED.all(func(one): return made.shop.has(one)) and _known(made)):
		return null
	if made.phase == Phase.MATCH and not (Match.SAVED + Match.STREAMS).all(func(one): return made.game.has(one)):
		return null
	run.number = made.number.to_int()
	for one in SAVED:
		run.set(one, made[one])
	run.shop = Shop.new(run.team, run.number)
	run.shop.from_save(made.shop)
	if made.game:
		run.game = Match.from_save(run.team, run._rival, made.game)
	return run


## Every id in it is still one of ours.
static func _known(made: Dictionary) -> bool:
	if not Rivals.LEVELS.has(made.difficulty) or not made.team.has_all(Teams.whole({}).keys() + ["cards", "offense", "defense", "offense_perks", "defense_perks"]):
		return false
	var ids := []
	for coach in made.team.heads + made.heads[0] + made.heads[1]:
		ids.append([Perks.HEAD, coach])
	for coach in made.team.assistants:
		ids.append([Perks.ASSISTANT, coach])
	for perk in made.team.offense_perks + made.team.defense_perks + made.choices.map(func(one): return one.perk):
		ids.append([Perks.PERK, perk])
	for card in made.team.cards + made._rival.get("team", {}).get("cards", []):
		ids.append([Perks.CARD, card.effect])
	for family in 4:
		for one in made.team.offense_upgrades[family]:
			ids.append([Perks.PLAYER, one])
		for one in made.team.defense_upgrades[family]:
			ids.append([Perks.DEFENDER, one])
	var offers: Array = made.shop.offers.TEAM + made.shop.offers.PLAYBOOK
	return made.news.all(func(one): return one in NEWS) and ids.all(func(one): return not one[1] or Perks.TABLE[one[0]].has(one[1])) and offers.all(func(one): return Items.TABLE.has(one.kind) and Items.TABLE[one.kind].has(one.name))
