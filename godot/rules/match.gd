extends RefCounted
## One match: its state, its dice, and every decision. No screen here.
##
## The player is side YOU. The rival's scheme and its defenders' power live only in the private parts below: no event,
## hand, or scene holds them, so a screen can't show them. Ask "phase" what is needed next, then call the matching
## decision; each returns the events it caused, oldest first.

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Teams = preload("res://rules/teams.gd")
const Ai = preload("res://rules/rival_ai.gd")
const Dice = preload("res://rules/dice.gd")

enum { YOU, RIVAL }
## TOSS: call_toss. CHOICE: choose_ball. KICK: kick. OFFENSE: play, punt, kick_field_goal. SCHEME: choose_scheme.
## TRY: kick_try or go_for_two. TWO: play or kick_try. And play() of a Challenge, whenever can_challenge().
enum Phase { TOSS, CHOICE, KICK, OFFENSE, SCHEME, TRY, TWO, OVER }

const TOUCHBACK_SPOT := 25
const OVERTIME := 3  # the next score wins, with no clock
const TRY_SPOT := 97
const LATE := 120


class Team:
	const RESTED := [Rules.FULL, Rules.FULL, Rules.FULL, Rules.FULL]

	var team: Dictionary
	var dice
	var _offense := {}  # by play, every row that could act on it (Perks.ready)...
	var _defense := []  # ... by the defender who leads the scheme, then by play...
	var _cards := {}  # ... and by card id
	var copies := [0, 0, 0, 0]  # of each play, in the deck
	var hand_size := Rules.HAND_SIZE
	var draw := []
	var hand := []
	var discard := []
	var offense_left := RESTED.duplicate()  # each player's stamina left, in parts of Rules.FULL
	var defense_left := RESTED.duplicate()
	var uses := {}  # by card id, all match
	var plays := []  # this drive
	var last_scheme := -1
	var wear_down := 0  # yards added to the next scheme

	func _init(which: Dictionary, deck_dice) -> void:
		team = Teams.whole(which)
		dice = deck_dice
		_ready_effects()
		hand_size += Perks.total(offense_effects(0, 0, {}), "hand")
		for card in team.cards.filter(Perks.is_play):
			copies[card.family] += 1

	## Everything is shuffled but what is used up, which stays in the discard pile.
	func new_drive() -> void:
		draw = dice.shuffled(team.cards.filter(func(card): return not is_used_up(card)))
		hand = []
		discard = discard.filter(is_used_up)
		for i in hand_size:
			_fill(i, i == hand_size - 1)
		offense_left = offense_left.map(func(left): return _rested(left, Rules.BAR))
		plays = []

	static func _rested(left: int, by: int) -> int:
		return mini(left + by, Rules.FULL)

	## Halftime, or overtime.
	func rest() -> void:
		offense_left = RESTED.duplicate()
		defense_left = RESTED.duplicate()

	## The drive is over. The defender who led the scheme paid play by play (tire), and the other three have rested.
	func led(family: int) -> void:
		defense_left = range(4).map(func(f): return defense_left[f] if f == family else _rested(defense_left[f], Rules.BAR))

	## He faced one more play.
	func tire(leader: int, cost: int) -> void:
		defense_left[leader] -= cost

	## Everything that acts on this play right now, for the player who runs it. -2 is the field goal.
	func offense_effects(family: int, card_id: int, now: Dictionary) -> Array:
		return Perks.active(_offense[family] + _cards.get(card_id, []), family, now)

	## ... and for the defender he faces, who leads the scheme.
	func defense_effects(leader: int, family: int, now: Dictionary) -> Array:
		return Perks.active(_defense[leader][family], family, now)

	func _ready_effects() -> void:
		for family in Rules.FAMILIES + [Perks.FIELD_GOAL]:
			_offense[family] = []
			for one in Teams.items_on(team, "offense", family):
				_offense[family] += Perks.ready(one[0], one[1], family)
		_defense = Rules.FAMILIES.map(func(leader):
			var items := Teams.items_on(team, "defense", leader)
			return Rules.FAMILIES.map(func(family): return items.reduce(func(all, one): return all + Perks.ready(one[0], one[1], family), [])))
		for card in team.cards.filter(Perks.is_play):
			_cards[card.id] = Perks.ready(Perks.CARD, card.effect, card.family)
			for name in card.get("upgrades", []):
				_cards[card.id] += Perks.ready(Perks.CARD_UPGRADE, name, card.family)

	## Swap the played card, and tire and rest the players.
	func use(id: int, cost: int, next_scheme: int) -> void:
		var card := _throw(id)
		for family in 4:
			offense_left[family] = offense_left[family] - cost if family == card.family else _rested(offense_left[family], Rules.SNAP_REST)
		plays.append(card.family)
		wear_down += next_scheme

	## A special card has done what it does. It may not be in the hand: then the play it undid had drawn it.
	func use_special(id: int) -> void:
		if hand.any(func(one): return one.id == id):
			_throw(id)
			return
		var card: Dictionary = team.cards.filter(func(one): return one.id == id)[0]
		draw.erase(card)
		discard.append(card)
		uses[id] = uses.get(id, 0) + 1

	func is_used_up(card: Dictionary) -> bool:
		return Perks.is_used_up(card, uses)

	## From the hand to the discard pile, and another card in its place.
	func _throw(id: int) -> Dictionary:
		var card: Dictionary = hand.filter(func(one): return one.id == id)[0]
		var at := hand.find(card)
		discard.append(card)
		hand.remove_at(at)
		uses[id] = uses.get(id, 0) + 1
		_fill(at)
		return card

	## Draws one card into this place, if there is one. A hand always has a play: with none in it, and nothing more to come ("last"), the next play in the deck
	## is drawn instead.
	func _fill(at: int, last := true) -> void:
		var needs_play := last and not hand.any(Perks.is_play)
		if draw.is_empty() or needs_play and not draw.any(Perks.is_play):
			var back: Array = discard.filter(func(card): return not is_used_up(card))
			if back:
				draw = dice.shuffled(draw + back)
				discard = discard.filter(is_used_up)
		if draw.is_empty():
			return
		var which := draw.size() - 1
		while needs_play and which > 0 and not Perks.is_play(draw[which]):
			which -= 1
		hand.insert(at, draw.pop_at(which))

	const KEPT := ["draw", "hand", "discard", "offense_left", "defense_left", "uses", "plays", "last_scheme", "wear_down"]

	func remember() -> Dictionary:
		var kept := {}
		for name in KEPT:
			kept[name] = get(name).duplicate() if get(name) is Array or get(name) is Dictionary else get(name)
		return kept


var rival: Dictionary  # {name, color, labels, ...}, without its team
var phase := Phase.TOSS
var score := [0, 0]
var half := 1
var clock := Rules.HALF_SECONDS
var ball := YOU
var spot := TOUCHBACK_SPOT  # yards from the ball's own goal line
var down := 1
var to_go := 10
var kicker := YOU
var kick_kind := "kickoff"
var tries := true  # off: a touchdown is 7 points, as in the Python practice match
var _opening_kicker := YOU
var _teams := []
var _schemes := [{}, {}]  # the defense's, for this drive
var _dice
var _kicks
var _toss
var _rival_toss
var _rival_plays_dice
var _rival_schemes_dice
var _rival_past := []  # its schemes
var _rival_plays := []
var _rival_seen := {}
var _counts := [[0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0]]  # each team's, by COUNTED; replaced whole, never changed, so a Challenge can put the old ones back
var _undo := {}  # everything as it was before your last play, while it can still be challenged

const COUNTED := ["RUSHING", "PASSING", "PLAYS", "BIG PLAYS", "TURNOVERS", "LONGEST PLAY"]
const UNDONE := ["_counts", "phase", "score", "ball", "spot", "down", "to_go", "kicker", "kick_kind", "_schemes", "_rival_seen"]


## "dice" can replace the streams (tests replay recorded ones): {toss, rival_toss, plays, kicks, rival_plays, rival_schemes, deck, rival_deck}.
func _init(team: Dictionary, against: Dictionary, number: int, dice := {}) -> void:
	rival = against.duplicate()
	rival.erase("team")  # a screen may read this
	var stream := func(name: String): return dice[name] if dice.has(name) else Dice.new(name, number)
	_dice = stream.call("plays")
	_kicks = stream.call("kicks")
	_rival_plays_dice = stream.call("rival_plays")
	_rival_schemes_dice = stream.call("rival_schemes")
	_teams = [Team.new(team, stream.call("deck")), Team.new(against.team, stream.call("rival_deck"))]
	_toss = stream.call("toss")
	_rival_toss = stream.call("rival_toss")


# -- what a screen may show ------------------------------------------------------------------


func scene() -> Dictionary:
	return {ball = ball, spot = spot, down = down, to_go = to_go, clock = clock, half = half, score = score.duplicate()}


## Your cards, exactly as they would play now: {id, family, effect, low, high, big_play, turnover, miss, loss, ...}. "helpers"
## are your coaches' effects on it, and nobody else's. A special card is {id, family (Perks.NO_PLAY), effect, can (whether it can be played now), undoes}.
func hand() -> Array:
	if phase not in [Phase.OFFENSE, Phase.TWO]:
		return []
	var shown: Array = _teams[YOU].hand.map(func(card): return _read_card(YOU, card, false) if Perks.is_play(card) else _read_special(card))
	for card in shown.filter(Perks.is_play):
		card.erase("inside")  # even past the end of the range, only the window shows
		if phase == Phase.TWO:
			card.seconds = 0
	return shown


## Only the plays among them.
func plays() -> Array:
	return hand().filter(Perks.is_play)


## The special cards still in your hand that can be played now, also once your drive is over.
func ready_specials() -> Array:
	return _teams[YOU].hand.filter(func(card): return not Perks.is_play(card)).map(_read_special).filter(func(card): return card.can)


func _read_special(card: Dictionary) -> Dictionary:
	return {id = card.id, family = card.family, effect = card.effect, can = not _undo.is_empty(), undoes = _undo.get("what", {}).duplicate()}


## Your deck and discard pile: {deck (only how many), discard ([{id, family, effect, upgrades, used}], the newest last)}. What is left in the deck is never said.
## Before your first drive, every card is in the deck.
func piles() -> Dictionary:
	var team: Team = _teams[YOU]
	return {deck = team.draw.size() if team.hand else team.team.cards.size() - team.discard.size(), discard = team.discard.map(func(card):
		return {id = card.id, family = card.family, effect = card.effect, upgrades = card.get("upgrades", []).duplicate(), used = team.is_used_up(card)})}


## Your four schemes for the next defensive drive: {family, stops (in yards), perk_stops (how many of them are his perk's), same (it was last drive's too), power, full_power, stamina (what its leader has
## left), uses (what one play of the drive will take), turnover (his extra chance), perk, ..., helpers}. "helpers" are what your coaches add to it, or against
## the play it stops.
func schemes() -> Array:
	return _read_schemes(YOU)


## Your coaches who made your hand bigger, as each drive starts.
func hand_helpers() -> Array:
	return _teams[YOU].offense_effects(0, 0, {}).filter(func(one): return one.moves == "hand")


func your_scheme() -> int:
	return _schemes[YOU].get("family", -1)


func field_goal(side := YOU) -> Dictionary:
	var effects: Array = _teams[side].offense_effects(Perks.FIELD_GOAL, 0, _now(side, side))
	return {yards = 100 - spot + 10, percent = mini(100, Ai.field_goal_percent(spot) + Perks.total(effects, "field_goal")),
		helpers = effects if side == YOU else []}


## Both teams' totals so far: [[name, yours, theirs], ...]. Plays from scrimmage only: no kicks or 2-point tries.
func stats() -> Array:
	var made := [["TOTAL YARDS", _counts[YOU][0] + _counts[YOU][1], _counts[RIVAL][0] + _counts[RIVAL][1]]]
	return made + range(COUNTED.size()).map(func(i): return [COUNTED[i], _counts[YOU][i], _counts[RIVAL][i]])


## What always counts for one of your players, read from the same card or scheme a match plays: {power, chance (big play, or a defender's
## turnover), stamina (his rating, or Rules.NEVER)}. He is rested and faces someone just as strong, with no scheme called, and no trigger but ALWAYS is true.
static func usual(yours: Dictionary, side: String, family: int) -> Dictionary:
	var average := Teams.make([[""], [""], [""], [""]], [50, 50, 50, 50], [50, 50, 50, 50])
	var game: RefCounted = new(yours, {team = average}, 0)
	for team in game._teams:  # not a first use, the same play again, or a switch
		team.plays = [family, family + 1 if family % 2 == 0 else family - 1]
	var card := {id = 0, family = family, effect = ""}
	var rating := Teams.rating(yours, side, family)
	if side == "defense":
		var power: int = game.schemes()[family].full_power
		average.offense[family] = power
		return {power = power, chance = game._read_card(RIVAL, card, false).turnover, stamina = rating}
	var power: int = game._read_card(YOU, card, false).full_power
	average.defense[family] = power
	return {power = power, chance = game._read_card(YOU, card, false).big_play, stamina = rating}


func can_punt() -> bool:
	return phase == Phase.OFFENSE and down == 4


## On 4th down, and on any down in the last 2:00 of a half, once there is a real chance.
func can_field_goal() -> bool:
	return phase == Phase.OFFENSE and (down == 4 or clock <= LATE) and field_goal().percent >= 10


## Until you decide anything else, your last play or missed field goal can be done over, with a Challenge in your hand.
func can_challenge() -> bool:
	return not ready_specials().is_empty()


## Whether this decision, one of the functions below, can be made now.
func may(what: String, with := []) -> bool:
	match what:
		"call_toss": return phase == Phase.TOSS and with.size() == 1
		"choose_ball": return phase == Phase.CHOICE and with.size() == 1
		"kick": return phase == Phase.KICK
		"play": return _teams[YOU].hand.any(func(card): return with == [card.id] and (phase in [Phase.OFFENSE, Phase.TWO] if Perks.is_play(card) else can_challenge()))
		"punt": return can_punt()
		"kick_field_goal": return can_field_goal()
		"kick_try": return phase in [Phase.TRY, Phase.TWO]
		"go_for_two": return phase == Phase.TRY
		"choose_scheme": return phase == Phase.SCHEME and with.size() == 1 and with[0] in Rules.FAMILIES
	return false


# -- decisions -------------------------------------------------------------------------------


## The winner chooses. A rival that wins it picks at random, so then the match is ready to kick off.
func call_toss(heads: bool) -> Array:
	assert(phase == Phase.TOSS)
	var landed: bool = _toss.roll() < 0.5
	var event := _event("toss", YOU, scene(), "", {called = heads, heads = landed, won = landed == heads})
	if event.won:
		phase = Phase.CHOICE
	else:
		start_with(YOU if _rival_toss.roll() < 0.5 else RIVAL)
	return [event]


func choose_ball(receive: bool) -> void:
	assert(phase == Phase.CHOICE)
	start_with(RIVAL if receive else YOU)


## Who kicks off. The other team kicks off the second half.
func start_with(side: int) -> void:
	_opening_kicker = side
	_next_kickoff(side)


func kick() -> Array:
	assert(phase == Phase.KICK)
	_undo = {}
	return [_punt(RIVAL) if kick_kind == "punt" else _kickoff()]


## Any card in your hand.
func play(id: int) -> Array:
	assert(may("play", [id]))
	for one in _teams[YOU].hand:
		if one.id == id:
			if not Perks.is_play(one):
				return _challenge(id)
			var card := _read_card(YOU, one, false)
			var before := _remember()
			return _can_undo([_two(YOU, card) if phase == Phase.TWO else _snap(YOU, card)], before)
	return []


func punt() -> Array:
	assert(can_punt())
	_undo = {}
	return [_punt(YOU)]


func kick_field_goal() -> Array:
	assert(can_field_goal())
	var before := _remember()
	return _can_undo([_field_goal(YOU)], before)


## Your last play never happened: everything is as it was, but the time it used is gone, and the Challenge is used up. The next roll is a new one.
func _challenge(id: int) -> Array:
	var before := scene()
	for name in UNDONE:
		set(name, _undo[name])
	for side in 2:
		for name in Team.KEPT:
			_teams[side].set(name, _undo.teams[side][name])
	_undo = {}
	_teams[YOU].use_special(id)
	return [_event("challenge", YOU, before, "")]


func _remember() -> Dictionary:
	_undo = {}
	if _teams[YOU].team.cards.all(func(card): return Perks.is_play(card) or _teams[YOU].is_used_up(card)):  # nothing could undo it
		return {}
	var kept := {teams = _teams.map(func(team): return team.remember()), half = half}
	for name in UNDONE:
		kept[name] = get(name).duplicate() if get(name) is Array or get(name) is Dictionary else get(name)
	return kept


## Not after a made kick, or once the half or the match has ended.
func _can_undo(events: Array, before: Dictionary) -> Array:
	if half == before.get("half", 0) and clock > 0 and phase != Phase.OVER and events[-1].end != "field_goal":
		_undo = before
		if before:
			_undo.what = {}
			for name in ["kind", "family", "result", "yards", "end"]:
				if events[-1].has(name):
					_undo.what[name] = events[-1][name]
	return events


## The kick after a touchdown is always good. It is still there after go_for_two(), until a card is played.
func kick_try() -> Array:
	assert(phase in [Phase.TRY, Phase.TWO])
	_undo = {}
	return [_kick_try(YOU)]


## One play from the 3, with no clock. Nothing is decided until a card is played.
func go_for_two() -> void:
	assert(phase == Phase.TRY)
	_undo = {}
	phase = Phase.TWO
	_line_up_for_two()


## Your scheme for this drive, and the rival's whole drive against it.
func choose_scheme(family: int) -> Array:
	assert(phase == Phase.SCHEME)
	_undo = {}
	_set_scheme(YOU, schemes()[family])
	var events := []
	while events.is_empty() or events[-1].end == "":
		events.append(_rival_turn())
	if phase == Phase.TRY:
		if Ai.goes_for_two(clock, half, score[RIVAL] - score[YOU]):
			_line_up_for_two()
			var card := _rival_card()
			events.append(_two(RIVAL, card))
		else:
			events.append(_kick_try(RIVAL))
	return events


# -- the rival -------------------------------------------------------------------------------


func _rival_turn() -> Dictionary:
	var lead: int = score[RIVAL] - score[YOU]
	if Ai.last_chance_kick(spot, clock, half, lead):
		return _field_goal(RIVAL)
	if down == 4:
		match Ai.fourth_down(spot, to_go, clock, half, lead):
			"field_goal":
				return _field_goal(RIVAL)
			"punt":  # the punt itself waits for kick()
				phase = Phase.KICK
				kick_kind = "punt"
				kicker = RIVAL
				return _event("punt_next", RIVAL, scene(), "punt")
	return _snap(RIVAL, _rival_card())


## It picks from a hand read without your scheme, your defenders, or your perks; then the real card is played.
func _rival_card() -> Dictionary:
	var blind := _read_hand(RIVAL, true)
	var at := Ai.choose_card(rival, blind, to_go, _rival_seen, _rival_plays, _rival_plays_dice)
	var card := _read_card(RIVAL, _teams[RIVAL].hand[at], false)
	card.guess = blind[at]
	return card


# -- plays -----------------------------------------------------------------------------------


## What a trigger may ask about, for "owner"'s items on a play by "side".
func _now(owner: int, side: int) -> Dictionary:
	var team: Team = _teams[side]
	return {spot = spot, clock = clock, down = down, last_play = team.plays[-1] if team.plays else Perks.NO_PLAY, plays = team.plays,
		lead = score[owner] - score[1 - owner]}


## Your coaches' part in it. A bigger hand is no help to one card.
static func _coaches_of(effects: Array) -> Array:
	return effects.filter(func(one): return one.kind in [Perks.HEAD, Perks.ASSISTANT] and one.moves != "hand")


func _read_hand(side: int, blind: bool) -> Array:
	return _teams[side].hand.map(func(card): return _read_card(side, card, blind))


## A card as it would be played now, against the defender who leads the scheme. A blind reading leaves out everything about the defense.
func _read_card(side: int, card: Dictionary, blind: bool) -> Dictionary:
	var team: Team = _teams[side]
	var other: Team = _teams[1 - side]
	var family: int = card.family
	var scheme: Dictionary = {} if blind else _schemes[1 - side]
	var leader: int = scheme.get("family", family)
	var now := _now(side, side)
	now.uses = team.uses.get(card.id, 0)
	now.copies = team.copies[family]
	var theirs := _now(1 - side, side)
	theirs.same_scheme = scheme.get("same")
	var left: int = team.offense_left[family]
	var foe_left: int = other.defense_left[leader]
	var own := _fade(team.offense_effects(family, card.id, now), "big_play", team.team.big_play[family], left)
	var against := [] if blind else _fade(other.defense_effects(leader, family, theirs), "turnover", other.team.takeaways[leader], foe_left)
	var ours := Perks.totals(own)
	var foes := Perks.totals(against)
	var full: int = team.team.offense[family] + ours.get("power", 0)
	var who := {power = full - Rules.tired_power(left), full_power = full, stamina = left, scheme = scheme, yards = ours.get("window", 0) + foes.get("window", 0),
		against = Rules.AVERAGE_POWER if blind else other.team.defense[leader] + foes.get("power", 0) - Rules.tired_power(foe_left)}
	for moves in ["max_yards", "big_play", "turnover", "miss", "loss"]:
		who[moves] = ours.get(moves, 0) + foes.get(moves, 0)
	who.big_play += _stat(team.team.big_play[family], left)
	who.turnover += 0 if blind else _stat(other.team.takeaways[leader], foe_left)
	who.next_scheme = ours.get("next_scheme", 0)
	var cost := func(more: int): return mini(0 if ours.has("free") else Rules.play_cost(mini(team.team.offense_stamina[family] + more, Rules.MOST_RATING) + foes.get("rival_stamina", 0)), left)
	own = _savers(own, cost)
	who.leader_uses = 0 if blind else _lead_cost(other, leader, against, foe_left)
	var shown := Rules.read_card(family, who)
	var seconds: int = Rules.PLAYS[family].seconds
	shown.seconds = (seconds + 1) / 2 if ours.has("half_clock") else seconds
	shown.uses = cost.call(ours.get("stamina", 0))  # what this play will really take
	shown.id = card.id
	shown.effect = card.effect
	shown.effect_on = own.any(func(one): return one.kind == Perks.CARD)
	shown.upgraded = card.get("upgrades", []).size()
	shown.perk = team.team.offense_perks[family]
	shown.perk_on = own.any(func(one): return one.kind == Perks.PERK)
	shown.perk_chance = _perk_chance(own, "big_play")
	if side == RIVAL:
		shown.your_perk_chance = _perk_chance(against, "turnover")
	# what saves your defender's stamina is shown on his scheme's card, and what stops more only against the play it stops (_run)
	shown.helpers = _coaches_of(own if side == YOU else against.filter(func(one): return one.moves not in ["stamina", "stops"] and (shown.uses or one.moves != "rival_stamina")))
	return shown


## Extra chances shrink to the same share as his stamina. A minus stat never fades.
static func _stat(stat: int, left: int) -> int:
	return stat if stat < 0 else Rules.left_of(stat, left)


## The same for his items, each with what it really still adds after the stat and the ones before it, so they add up to the
## number on the card. One with nothing left is gone.
static func _fade(effects: Array, moves: String, stat: int, left: int) -> Array:
	if left == Rules.FULL:
		return effects
	var sum := maxi(0, stat)
	var kept := []
	for one in effects:
		if one.moves == moves and one.by > 0:
			var still := Rules.left_of(sum + one.by, left) - Rules.left_of(sum, left)
			sum += one.by
			if still:
				kept.append(one.merged({by = still}, true))
		else:
			kept.append(one)
	return kept


## What his perk really adds to that chance now, for its line.
static func _perk_chance(effects: Array, moves: String) -> int:
	return Perks.total(effects.filter(func(one): return one.kind == Perks.PERK), moves)


## What one play takes from the defender who leads the scheme: never more than he has left.
static func _lead_cost(team: Team, leader: int, effects: Array, has: int) -> int:
	return mini(Rules.lead_cost(team.team.defense_stamina[leader] + Perks.total(effects, "stamina")), has)


## Leaves out what saves no stamina, now that the ones before it have. "cost" is what a play takes with this much more.
static func _savers(effects: Array, cost: Callable) -> Array:
	var more := 0
	var kept := []
	for one in effects:
		if one.moves == "stamina":
			more += one.by
			if cost.call(more) == cost.call(more - one.by):
				continue
		kept.append(one)
	return kept


func _read_schemes(side: int) -> Array:
	return Rules.FAMILIES.map(func(family): return _read_scheme(side, family, family == _teams[side].last_scheme))


func _read_scheme(side: int, family: int, same: bool) -> Dictionary:
	var team: Team = _teams[side]
	var now := _now(side, 1 - side)
	now.same_scheme = same
	var left: int = team.defense_left[family]
	var effects := _fade(team.defense_effects(family, family, now), "turnover", team.team.takeaways[family], left)
	var scheme := Rules.read_scheme(family, team.wear_down + Perks.total(effects, "stops"))
	scheme.same = same
	scheme.stamina = left
	scheme.uses = _lead_cost(team, family, effects, left)
	scheme.full_power = team.team.defense[family] + Perks.total(effects, "power")
	scheme.power = maxi(0, scheme.full_power - Rules.tired_power(left))
	scheme.perk = team.team.defense_perks[family]
	scheme.perk_on = effects.any(func(one): return one.kind == Perks.PERK)
	scheme.perk_stops = Perks.total(effects.filter(func(one): return one.kind == Perks.PERK), "stops")
	scheme.perk_chance = _perk_chance(effects, "turnover")
	scheme.turnover = _stat(team.team.takeaways[family], left) + Perks.total(effects, "turnover")
	scheme.helpers = _coaches_of(_savers(effects, func(more): return mini(Rules.lead_cost(team.team.defense_stamina[family] + more), left)))
	return scheme


## One snap of exactly what the card shows. "landed" is where in its window; a big play adds to it.
func _roll(card: Dictionary) -> Dictionary:
	var play: Dictionary = Rules.PLAYS[card.family]
	var roll: float = 100 * _dice.roll()
	var result := "gain"
	for one in [["turnover", card.turnover], ["incompletion", card.miss], ["loss", card.loss], ["big_play", card.big_play]]:
		if roll < one[1]:
			result = one[0]
			break
		roll -= one[1]
	if result == "loss":
		return {result = result, landed = 0, yards = -_dice.between(play.loss_yards[0], play.loss_yards[1])}
	if result in ["turnover", "incompletion"]:
		return {result = result, landed = 0, yards = 0}
	var landed: int = _dice.between(card.low, card.high)
	var more: int = _dice.between(play.big_yards[0], play.big_yards[1]) if result == "big_play" else 0
	return {result = result, landed = landed, yards = landed + more}


## Rolls a card and swaps it: what every snap does.
func _run(side: int, card: Dictionary) -> Dictionary:
	var rolled := _roll(card)
	rolled.yards = clampi(rolled.yards, 1 - spot, 100 - spot)  # never past a goal line; no safeties
	_teams[side].use(card.id, card.uses, card.inside.next_scheme)
	var leader: int = _schemes[1 - side].family
	if side == RIVAL:
		rolled.your_leader = [_leader(leader)]
	_teams[1 - side].tire(leader, card.inside.leader_uses)
	if side == RIVAL:
		rolled.your_leader.append(_leader(leader))
	rolled.family = card.family
	rolled.perk = card.perk
	rolled.perk_on = card.perk_on
	rolled.perk_chance = card.perk_chance
	rolled.helpers = card.helpers.filter(func(one): return Perks.helped(one, rolled.result))
	if side == RIVAL:
		rolled.your_perk_chance = card.your_perk_chance
		_rival_plays.append(card.family)
		if rolled.result == "gain":  # what anyone watching saw: better or worse than usual
			_rival_seen[card.family] = Ai.surprise(card.guess, rolled.yards)
		rolled.matchup = Rules.matchup(card.family, leader, rolled.yards, to_go)
		if card.family == leader:  # a stronger scheme helps only against the play it stops
			rolled.helpers += _schemes[YOU].helpers.filter(func(one): return one.moves == "stops" and Perks.helped(one, rolled.result))
	return rolled


## How your leader is now, for the screen: what he has left, his power, and his power when rested.
func _leader(leader: int) -> Dictionary:
	var now := _read_scheme(YOU, leader, false)
	return {stamina = now.stamina, power = now.power, full_power = now.full_power}


func _count(side: int, play: Dictionary) -> void:
	var made: Array = _counts[side].duplicate()
	made[0 if Rules.is_run(play.family) else 1] += play.yards
	made[2] += 1
	made[3] += int(play.result == "big_play")
	made[4] += int(play.result == "turnover")
	made[5] = maxi(made[5], play.yards)
	_counts = [made, _counts[RIVAL]] if side == YOU else [_counts[YOU], made]


func _snap(side: int, card: Dictionary) -> Dictionary:
	var before := scene()
	var rolled := _run(side, card)
	_use_clock(5 if rolled.result == "incompletion" else card.seconds)
	spot += rolled.yards
	to_go -= rolled.yards
	_count(side, rolled)
	var end := ""
	if rolled.result == "turnover":
		end = "fumble" if Rules.is_run(card.family) else "interception"
	elif spot >= 100:
		end = "touchdown"
		score[side] += 6 if tries else 7
		if tries and _try_matters(side):
			phase = Phase.TRY
			return _event("play", side, before, end, rolled)
	elif to_go <= 0:
		rolled.first_down = true
		down = 1
		to_go = mini(10, 100 - spot)
	elif down == 4:
		end = "downs"
	else:
		down += 1
	return _finish("play", side, before, end, rolled)


# -- after a touchdown -----------------------------------------------------------------------


## Not in overtime, and not when time is up and no try could change who wins.
func _try_matters(side: int) -> bool:
	var lead: int = score[side] - score[1 - side]
	return half < OVERTIME and not (half == 2 and clock == 0 and (lead > 0 or lead < -2))


func _line_up_for_two() -> void:
	spot = TRY_SPOT
	down = 1
	to_go = 100 - TRY_SPOT


func _kick_try(side: int) -> Dictionary:
	var before := scene()
	score[side] += 1
	return _finish("kick_try", side, before, "touchdown", {good = true})


func _two(side: int, card: Dictionary) -> Dictionary:
	var before := scene()
	var rolled := _run(side, card)
	rolled.good = rolled.yards >= to_go
	spot += rolled.yards
	if rolled.good:
		score[side] += 2
	return _finish("two", side, before, "touchdown", rolled)


# -- kicks -----------------------------------------------------------------------------------


func _kickoff() -> Dictionary:
	var side := kicker
	var before := scene()
	_use_clock(10)
	var start := TOUCHBACK_SPOT
	if _kicks.roll() >= 0.58:
		start = clampi(roundi(_kicks.gauss(25.0, 6.0)), 5, 60)
	_new_drive(1 - side, start)
	return _finish("kickoff", side, before, "")


func _punt(side: int) -> Dictionary:
	var before := scene()
	_use_clock(10)
	var gross := roundi(clampf(_kicks.gauss(43.0, 5.0), 15, 70))
	var back := 0
	if _kicks.roll() < 0.48:
		back = roundi(clampf(_kicks.gauss(8.0, 4.0), 0, 40))
	var landed := spot + gross
	_new_drive(1 - side, TOUCHBACK_SPOT if landed >= 100 else 100 - landed + back)
	return _finish("punt", side, before, "punt" if side == YOU else "")


func _field_goal(side: int) -> Dictionary:
	var before := scene()
	var odds := field_goal(side)
	var good: bool = 100 * _kicks.roll() < odds.percent
	_use_clock(5)
	if good:
		score[side] += 3
	return _finish("field_goal", side, before, "field_goal" if good else "missed_field_goal", {good = good, distance = odds.yards, helpers = odds.helpers if good else []})


# -- the clock, drives, and halves -----------------------------------------------------------


## The clock stops once at 2:00 in each half, and overtime has none.
func _use_clock(seconds: int) -> void:
	if half < OVERTIME:
		var after := maxi(0, clock - seconds)
		clock = LATE if clock > LATE and after <= LATE else after


func _new_drive(side: int, start: int) -> void:
	for defense in 2:
		if _schemes[defense]:
			_teams[defense].led(_schemes[defense].family)
	_schemes = [{}, {}]
	_rival_seen = {}
	ball = side
	spot = start
	down = 1
	to_go = mini(10, 100 - start)
	_teams[side].new_drive()
	if side == RIVAL:
		phase = Phase.SCHEME
		return
	var options := _read_schemes(RIVAL)
	var family := Ai.choose_scheme(rival, options, _rival_past, _rival_schemes_dice)
	_rival_past.append(family)
	_set_scheme(RIVAL, options[family])
	phase = Phase.OFFENSE


func _set_scheme(side: int, scheme: Dictionary) -> void:
	_schemes[side] = {family = scheme.family, stops = scheme.stops, same = scheme.same, helpers = scheme.helpers}  # the rest changes as its leader tires
	_teams[side].last_scheme = scheme.family
	_teams[side].wear_down = 0


## Move on: a new half, the final whistle, or the next drive.
func _finish(kind: String, side: int, before: Dictionary, end: String, details := {}) -> Dictionary:
	var tied: bool = score[YOU] == score[RIVAL]
	if not tied and (half == OVERTIME or (half == 2 and clock == 0)):
		phase = Phase.OVER
		end = end if end else "game"
	elif clock == 0:
		end = end if end else "half"
		half += 1
		clock = Rules.HALF_SECONDS
		_schemes = [{}, {}]
		for team in _teams:
			team.rest()
		_next_kickoff(1 - _opening_kicker if half == 2 else _opening_kicker)
	elif end in ["touchdown", "field_goal"]:
		_next_kickoff(side)
	elif end and end != "punt":
		_new_drive(1 - side, 100 - spot)
	return _event(kind, side, before, end, details)


func _next_kickoff(by: int) -> void:
	phase = Phase.KICK
	kick_kind = "kickoff"
	kicker = by


func _event(kind: String, side: int, before: Dictionary, end: String, details := {}) -> Dictionary:
	var event := {kind = kind, side = side, before = before, after = scene(), end = end}
	event.merge(details)
	return event


# -- saving ----------------------------------------------------------------------------------


const SAVED := ["_counts", "phase", "score", "half", "clock", "ball", "spot", "down", "to_go", "kicker", "kick_kind", "tries", "_opening_kicker", "_schemes",
	"_rival_past", "_rival_plays", "_rival_seen"]
const STREAMS := ["_dice", "_kicks", "_toss", "_rival_toss", "_rival_plays_dice", "_rival_schemes_dice"]


## Everything that isn't the two teams, to carry on from exactly here.
func to_save() -> Dictionary:
	var made := {undo = _undo.duplicate(true)}
	for name in SAVED:
		made[name] = get(name).duplicate(true) if get(name) is Array or get(name) is Dictionary else get(name)
	for name in STREAMS:
		made[name] = get(name).to_text()
	made.decks = _teams.map(func(team): return team.dice.to_text())
	made.teams = _teams.map(func(team): return _ids(team.remember()))
	if _undo:
		made.undo.teams = _undo.teams.map(_ids)
	return made


## The match as it was, with the same two teams.
static func from_save(team: Dictionary, against: Dictionary, made: Dictionary) -> RefCounted:
	var game: RefCounted = new(team, against, 0)
	for name in SAVED:
		game.set(name, made[name])
	game._rival_seen = _numbered(made._rival_seen)
	for name in STREAMS:
		game.get(name).from_text(made[name])
	for side in 2:
		game._teams[side].dice.from_text(made.decks[side])
		var kept := _cards(made.teams[side], game._teams[side].team.cards)
		for name in kept:
			game._teams[side].set(name, kept[name])
	if made.undo:
		game._undo = made.undo
		game._undo._rival_seen = _numbered(made.undo._rival_seen)
		game._undo.teams = [0, 1].map(func(side): return _cards(made.undo.teams[side], game._teams[side].team.cards))
	return game


## A card is saved as its id...
static func _ids(kept: Dictionary) -> Dictionary:
	var made := kept.duplicate(true)
	for pile in ["draw", "hand", "discard"]:
		made[pile] = kept[pile].map(func(card): return card.id)
	return made


## ... and is the team's own card again.
static func _cards(kept: Dictionary, all: Array) -> Dictionary:
	var made := kept.duplicate(true)
	for pile in ["draw", "hand", "discard"]:
		made[pile] = kept[pile].map(func(id): return all.filter(func(card): return card.id == id)[0])
	made.uses = _numbered(kept.uses)
	return made


## A file turns numbers that name things into text.
static func _numbered(what: Dictionary) -> Dictionary:
	var made := {}
	for key in what:
		made[int(str(key))] = what[key]
	return made
