extends RefCounted
## One match: its state, its dice, and every decision. No screen here.
##
## The player is side YOU. The rival's scheme and its defenders' power live only in the private parts below: no event,
## hand, or scene holds them, so a screen can't show them. Ask "phase" what is needed next, then call the matching
## decision; each returns the events it caused, oldest first.

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Ai = preload("res://rules/rival_ai.gd")
const Dice = preload("res://rules/dice.gd")

enum { YOU, RIVAL }
## KICK: kick(). OFFENSE: play, punt, field_goal. SCHEME: choose_scheme. TRY: kick_try or go_for_two. TWO: play or kick_try.
enum Phase { KICK, OFFENSE, SCHEME, TRY, TWO, OVER }

const HAND_SIZE := 4
const TOUCHBACK_SPOT := 25
const OVERTIME := 3  # the next score wins, with no clock
const TRY_SPOT := 97
const LATE := 120
const WEAR_DOWN_YARDS := 2
const FULL := 2 * Rules.FULL_BARS  # stamina is counted in half bars


class Team:
	var team: Dictionary
	var dice
	var draw := []
	var hand := []
	var discard := []
	var half_bars := [FULL, FULL, FULL, FULL]
	var uses := {}  # by card id, all match
	var plays := []  # this drive
	var last_scheme := -1
	var wear_down := 0  # yards added to the next scheme

	func _init(which: Dictionary, deck_dice) -> void:
		team = which
		dice = deck_dice

	func new_drive() -> void:
		draw = dice.shuffled(team.cards)
		hand = []
		discard = []
		for i in HAND_SIZE:
			hand.append(draw.pop_back())
		half_bars = [FULL, FULL, FULL, FULL]
		plays = []

	## Swap the played card, and tire and rest the players.
	func use(card: Dictionary, extra_bars: int) -> void:
		var at := hand.find(card)
		discard.append(card)
		if draw.is_empty():
			draw = dice.shuffled(discard)
			discard = []
		hand[at] = draw.pop_back()
		for family in 4:
			if family != card.family:
				half_bars[family] = mini(FULL, half_bars[family] + 1)
			elif card.effect != "FRESH LEGS" and not Perks.amount(team.offense_perks[family], "never_tired", {}):
				half_bars[family] = maxi(0, half_bars[family] - 2 - 2 * extra_bars)
		uses[card.id] = uses.get(card.id, 0) + 1
		plays.append(card.family)
		if card.effect == "WEAR DOWN":
			wear_down += WEAR_DOWN_YARDS


var rival: Dictionary
var phase := Phase.KICK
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
var _rival_plays_dice
var _rival_schemes_dice
var _rival_past := []  # its schemes
var _rival_plays := []
var _rival_seen := {}


## "dice" can replace the streams (tests replay recorded ones): {toss, plays, kicks, rival_plays, rival_schemes, deck, rival_deck}.
func _init(team: Dictionary, against: Dictionary, number: int, dice := {}) -> void:
	rival = against
	var stream := func(name: String): return dice[name] if dice.has(name) else Dice.new(name, number)
	_dice = stream.call("plays")
	_kicks = stream.call("kicks")
	_rival_plays_dice = stream.call("rival_plays")
	_rival_schemes_dice = stream.call("rival_schemes")
	_teams = [Team.new(team, stream.call("deck")), Team.new(against.team, stream.call("rival_deck"))]
	_opening_kicker = stream.call("toss").between(YOU, RIVAL)
	kicker = _opening_kicker


# -- what a screen may show ------------------------------------------------------------------


func scene() -> Dictionary:
	return {ball = ball, spot = spot, down = down, to_go = to_go, clock = clock, half = half, score = score.duplicate()}


## Your four cards, exactly as they would play now: {id, family, effect, low, high, big_play, turnover, miss, loss, ...}.
func hand() -> Array:
	if phase not in [Phase.OFFENSE, Phase.TWO]:
		return []
	var shown := _read_hand(YOU, false)
	for card in shown:
		card.erase("push")  # even past the end of the range, only the window shows
		if phase == Phase.TWO:
			card.seconds = 0
	return shown


## Your four schemes for the next defensive drive. "stops" is in yards.
func schemes() -> Array:
	return _read_schemes(YOU)


func your_scheme() -> int:
	return _schemes[YOU].get("family", -1)


func field_goal() -> Dictionary:
	return {yards = 100 - spot + 10, percent = Ai.field_goal_percent(spot)}


func can_punt() -> bool:
	return phase == Phase.OFFENSE and down == 4


## On 4th down, and on any down in the last 2:00 of a half, once there is a real chance.
func can_field_goal() -> bool:
	return phase == Phase.OFFENSE and (down == 4 or clock <= LATE) and Ai.field_goal_percent(spot) >= 10


# -- decisions -------------------------------------------------------------------------------


func kick() -> Array:
	assert(phase == Phase.KICK)
	return [_punt(RIVAL) if kick_kind == "punt" else _kickoff()]


func play(id: int) -> Array:
	assert(phase in [Phase.OFFENSE, Phase.TWO])
	for card in _read_hand(YOU, false):
		if card.id == id:
			return [_two(YOU, card) if phase == Phase.TWO else _snap(YOU, card)]
	assert(false, "That card is not in your hand.")
	return []


func punt() -> Array:
	assert(can_punt())
	return [_punt(YOU)]


func kick_field_goal() -> Array:
	assert(can_field_goal())
	return [_field_goal(YOU)]


## The kick after a touchdown is always good. It is still there after go_for_two(), until a card is played.
func kick_try() -> Array:
	assert(phase in [Phase.TRY, Phase.TWO])
	return [_kick_try(YOU)]


## One play from the 3, with no clock. Nothing is decided until a card is played.
func go_for_two() -> void:
	assert(phase == Phase.TRY)
	phase = Phase.TWO
	_line_up_for_two()


## Your scheme for this drive, and the rival's whole drive against it.
func choose_scheme(family: int) -> Array:
	assert(phase == Phase.SCHEME)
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
	var card: Dictionary = _read_hand(RIVAL, false)[at]
	card.guess = blind[at]
	return card


# -- plays -----------------------------------------------------------------------------------


## What perks look at. The offense's own and the defense's both read it.
func _moment(side: int, family: int) -> Dictionary:
	return {down = down, new_play = family not in _teams[side].plays, to_goal = 100 - spot}


func _read_hand(side: int, blind: bool) -> Array:
	var team: Team = _teams[side]
	var other: Dictionary = _teams[1 - side].team
	var read := []
	for card in team.hand:
		var family: int = card.family
		var perk: String = team.team.offense_perks[family]
		var now := _moment(side, family)
		var perks := {window = Perks.amount(perk, "window", now), big_play = Perks.amount(perk, "big_play", now)}
		if not blind:
			perks.window += Perks.amount(other.defense_perks[family], "rival_window", now)
			perks.turnover = Perks.amount(other.defense_perks[family], "rival_turnover", now)
		var copies: int = team.team.cards.filter(func(one): return one.family == family).size()
		var shown := Rules.read_card(family, card.effect,
			{spot = spot, clock = clock, last_play = team.plays[-1] if team.plays else -1, uses = team.uses.get(card.id, 0), copies = copies},
			team.team.offense[family], Rules.AVERAGE_POWER if blind else other.defense[family], team.half_bars[family],
			{} if blind else _schemes[1 - side], perks)
		shown.id = card.id
		shown.perk = perk
		shown.perk_on = Perks.counts(perk, now)
		read.append(shown)
	return read


func _read_schemes(side: int) -> Array:
	var team: Team = _teams[side]
	var read := []
	for family in 4:
		var scheme := Rules.read_scheme(family, family == team.last_scheme, team.wear_down)
		var perk: String = team.team.defense_perks[family]
		var now := {new_scheme = family != team.last_scheme, to_goal = 100 - spot}
		scheme.stops += Perks.amount(perk, "stops", now)
		scheme.power = team.team.defense[family]
		scheme.perk = perk
		scheme.perk_on = Perks.counts(perk, now)
		read.append(scheme)
	return read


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
	var defender: String = _teams[1 - side].team.defense_perks[card.family]
	var extra := Perks.amount(defender, "rival_bars", _moment(side, card.family))
	for one in _teams[side].hand:
		if one.id == card.id:
			_teams[side].use(one, extra)
			break
	rolled.family = card.family
	rolled.perk = card.perk
	rolled.perk_on = card.perk_on
	if side == RIVAL:
		_rival_plays.append(card.family)
		if rolled.result == "gain":  # what anyone watching saw: better or worse than usual
			_rival_seen[card.family] = Ai.surprise(card.guess, rolled.yards)
		var yours: int = _schemes[YOU].family
		rolled.matchup = "stopped" if card.family == yours else "beaten" if card.family == Rules.OPPOSITES[yours] else ""
	return rolled


func _snap(side: int, card: Dictionary) -> Dictionary:
	var before := scene()
	var rolled := _run(side, card)
	_use_clock(5 if rolled.result == "incompletion" else card.seconds)
	spot += rolled.yards
	to_go -= rolled.yards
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
	var odds := field_goal()
	var good: bool = 100 * _kicks.roll() < odds.percent
	_use_clock(5)
	if good:
		score[side] += 3
	return _finish("field_goal", side, before, "field_goal" if good else "missed_field_goal", {good = good, distance = odds.yards})


# -- the clock, drives, and halves -----------------------------------------------------------


## The clock stops once at 2:00 in each half, and overtime has none.
func _use_clock(seconds: int) -> void:
	if half < OVERTIME:
		var after := maxi(0, clock - seconds)
		clock = LATE if clock > LATE and after <= LATE else after


func _new_drive(side: int, start: int) -> void:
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
	_schemes[side] = scheme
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
