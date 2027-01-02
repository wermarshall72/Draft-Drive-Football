extends RefCounted
## A careful simulated player: its next decision in a match, as [name, what with], from only what a person can see.

const Rules = preload("res://rules/play_rules.gd")
const Match = preload("res://rules/match.gd")
const Ai = preload("res://rules/rival_ai.gd")
const TURNOVER := 0.25  # yards each 1% is worth, as in Ai.expected_gain


static func reach(made, card: Dictionary) -> float:  # the chance of a first down
	var yards := range(card.low, card.high + 1).filter(func(y): return y >= made.to_go).size()
	return yards * (100 - card.turnover - card.miss - card.loss) / 100.0 / (card.high - card.low + 1)


static func _worth(made, card: Dictionary) -> float:
	var chance := reach(made, card)
	var value: float = Ai.expected_gain(card) + (3 + made.down) * chance
	if made.down >= 3:
		value -= 1.5 * (1 - chance) * maxf(0, made.to_go - Ai.average(card)) / (5 - made.down)
	return value


## How likely each of their plays is, from their label and every play they have shown so far.
static func often(made) -> Array:
	return Rules.FAMILIES.map(func(f): return (4.0 if Rules.is_run(f) == made.rival.run_heavy else 1.0) + made._rival_plays.count(f))


## The yards a scheme saves in a drive, against plays this likely: its own play, its opposite, and its leader's power and takeaways on every play.
static func saves(scheme: Dictionary, plays: Array) -> float:
	var every: float = (scheme.power - Rules.AVERAGE_POWER) / 10.0 + TURNOVER * scheme.turnover
	return scheme.stops * plays[scheme.family] - Rules.SCHEME_GIVE * plays[Rules.OPPOSITES[scheme.family]] + every * plays.reduce(func(a, b): return a + b)


static func choose(made) -> Array:
	match made.phase:
		Match.Phase.TOSS: return ["call_toss", [true]]
		Match.Phase.CHOICE: return ["choose_ball", [true]]
		Match.Phase.KICK: return ["kick", []]
		Match.Phase.TRY: return ["kick_try", []]
		Match.Phase.SCHEME:
			var plays := often(made)
			var worth: Array = made.schemes().map(func(s): return saves(s, plays))
			return ["choose_scheme", [worth.find(worth.max())]]
	var lead: int = made.score[0] - made.score[1]
	var kick := "field_goal" if Ai.last_chance_kick(made.spot, made.clock, made.half, lead) else Ai.fourth_down(made.spot, made.to_go, made.clock, made.half, lead) if made.down == 4 else "go"
	var hand: Array = made.plays()
	if made.down == 4 and kick != "go" and lead > -20:  # they see their cards, so a good enough one is worth a try
		var best: float = hand.map(func(card): return reach(made, card)).max()
		if best >= (0.75 if kick == "field_goal" else 0.6 if made.spot >= 45 else 0.8):
			kick = "go"
	if kick == "field_goal" and made.can_field_goal():
		return ["kick_field_goal", []]
	if kick == "punt":
		return ["punt", []]
	var worth := hand.map(func(card): return _worth(made, card))
	return ["play", [hand[worth.find(worth.max())].id]]
