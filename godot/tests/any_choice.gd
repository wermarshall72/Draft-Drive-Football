extends RefCounted
## One decision, any at all: what the random matches and the same-seed check play with.

const P = preload("res://rules/match.gd").Phase


static func choose(game, dice) -> Array:
	if game.can_challenge() and dice.roll() < 0.3:
		return game.challenge()
	match game.phase:
		P.TOSS: return game.call_toss(dice.roll() < 0.5)
		P.CHOICE: game.choose_ball(dice.roll() < 0.5)
		P.KICK: return game.kick()
		P.SCHEME: return game.choose_scheme(dice.between(0, 3))
		P.TRY:
			if dice.roll() < 0.5: return game.kick_try()
			game.go_for_two()
		_:
			if game.phase == P.TWO and dice.roll() < 0.3: return game.kick_try()
			if game.can_field_goal() and dice.roll() < 0.5: return game.kick_field_goal()
			if game.can_punt() and dice.roll() < 0.5: return game.punt()
			var hand: Array = game.hand()
			return game.play(hand[dice.between(0, hand.size() - 1)].id)
	return []
