extends RefCounted
## One decision in a match, any at all: what the random matches, the random seasons, and the same-seed check play with.

const P = preload("res://rules/match.gd").Phase


static func choose(game, dice) -> Array:
	var picked := pick(game, dice)
	var events = game.callv(picked[0], picked[1])
	return events if events is Array else []


## [name, what with]
static func pick(game, dice) -> Array:
	if game.can_challenge() and dice.roll() < 0.3:
		return ["play", [_one_of(game.ready_specials(), dice)]]
	match game.phase:
		P.TOSS: return ["call_toss", [dice.roll() < 0.5]]
		P.CHOICE: return ["choose_ball", [dice.roll() < 0.5]]
		P.KICK: return ["kick", []]
		P.SCHEME: return ["choose_scheme", [dice.between(0, 3)]]
		P.TRY: return ["kick_try" if dice.roll() < 0.5 else "go_for_two", []]
		P.OVER: return ["finish_match", []]  # the season's, not the match's
	if game.phase == P.TWO and dice.roll() < 0.3: return ["kick_try", []]
	if game.can_field_goal() and dice.roll() < 0.5: return ["kick_field_goal", []]
	if game.can_punt() and dice.roll() < 0.5: return ["punt", []]
	return ["play", [_one_of(game.plays(), dice)]]


static func _one_of(cards: Array, dice) -> int:
	return cards[dice.between(0, cards.size() - 1)].id
