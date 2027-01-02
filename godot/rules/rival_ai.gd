extends RefCounted
## The rival's choices. It plays by the player's rules and guesses like a person: it is never given the player's scheme or hand.

const Rules = preload("res://rules/play_rules.gd")

const LIKED_PLAY := 1.0  # yards its own type of play is worth extra to it
const KEEP_LABEL := 4.0  # ... and while its label is in danger of not being true
const MISTAKES := 0.5
const REACHES := 3.0  # what a first down is worth extra to it, in yards
const OTHER_SCHEME := 0.45
const LAST_CHANCE_SECONDS := 30
## Real kicks by distance; past the last one the chance falls to nothing at 77 yards.
const KICKS := [[17, 0.950], [22, 0.936], [27, 0.880], [32, 0.813], [37, 0.744], [42, 0.652], [47, 0.588], [52, 0.486], [57, 0.387], [62, 0.385], [67, 0.10]]


static func _round(x: float) -> int:  # halves go to the even number, as in the original
	var down := floori(x)
	return down + (down & 1) if x - down == 0.5 else roundi(x)


static func average(card: Dictionary) -> float:
	return (card.low + card.high) / 2.0


static func surprise(card: Dictionary, yards: int) -> int:
	return _round(yards - average(card))


static func expected_gain(card: Dictionary) -> float:
	var play: Dictionary = Rules.PLAYS[card.family]
	var kept: int = 100 - card.turnover - card.miss - card.loss
	return (kept * average(card) + card.big_play * (play.big_yards[0] + play.big_yards[1]) / 2.0
		- card.loss * (play.loss_yards[0] + play.loss_yards[1]) / 2.0 - 25 * card.turnover) / 100.0


## An index in "hand", which was read without the player's scheme or defenders. "seen" is how far each play it ran this
## drive ended from what it expected; "past" is every play it has called.
static func choose_card(rival: Dictionary, hand: Array, to_go: int, seen: Dictionary, past: Array, dice) -> int:
	var own := past.filter(func(family): return Rules.is_run(family) == rival.run_heavy).size()
	var keep_to_type: bool = own - (past.size() - own) < 3
	var best := 0
	var most := -INF
	for i in hand.size():
		var now := Rules.pushed(hand[i], hand[i].inside.matchup + seen.get(hand[i].family, 0))
		var worth := expected_gain(now)
		if Rules.is_run(now.family) == rival.run_heavy:
			worth += KEEP_LABEL if keep_to_type else LIKED_PLAY
		if average(now) >= to_go:
			worth += REACHES
		worth += dice.gauss(0.0, MISTAKES)
		if worth > most:
			most = worth
			best = i
	return best


## It rests its defenders: a tired one's scheme is called less, by the yards that being tired costs him. It knows nothing of the player's hand.
static func choose_scheme(rival: Dictionary, schemes: Array, past: Array, dice) -> int:
	var own := past.filter(func(family): return Rules.is_run(family) == rival.blitz_heavy).size()
	var run: bool = rival.blitz_heavy
	if own - (past.size() - own) >= 2 and dice.roll() < OTHER_SCHEME:
		run = not run
	var options := schemes.filter(func(scheme): return Rules.is_run(scheme.family) == run)
	return options[dice.weighted(options.map(func(scheme): return maxf(0, scheme.stops - Rules.tired_power(scheme.stamina) / 10.0) ** 2 + 1))].family


static func field_goal_chance(spot: int) -> float:
	var distance := 100 - spot + 10
	if distance <= 17:
		return 0.97
	for i in range(1, KICKS.size()):
		if distance <= KICKS[i][0]:
			var part: float = (distance - KICKS[i - 1][0]) / float(KICKS[i][0] - KICKS[i - 1][0])
			return KICKS[i - 1][1] + part * (KICKS[i][1] - KICKS[i - 1][1])
	return maxf(0.0, 0.10 * (1.0 - (distance - 67) / 10.0))


static func field_goal_percent(spot: int) -> int:
	return _round(100 * field_goal_chance(spot))


## "punt", "field_goal", or "go".
static func fourth_down(spot: int, to_go: int, clock: int, half: int, lead: int) -> String:
	var chance := field_goal_chance(spot)
	if half == 2 and clock <= 120 and lead < 0:
		return "field_goal" if lead >= -3 and chance >= 0.35 else "go"
	if half > 2 and chance >= 0.35:
		return "field_goal"
	if chance >= 0.55:
		return "go" if to_go <= 1 else "field_goal"
	if spot >= 55 and to_go <= 3:
		return "go"
	return "field_goal" if chance >= 0.4 else "punt"


static func last_chance_kick(spot: int, clock: int, half: int, lead: int) -> bool:
	if half > 2 or clock > LAST_CHANCE_SECONDS or field_goal_chance(spot) < 0.35:
		return false
	return half == 1 or (lead >= -3 and lead <= 0)


## After its touchdown: it kicks, unless it is late and 2 points would tie or win. "lead" already has the 6.
static func goes_for_two(clock: int, half: int, lead: int) -> bool:
	return half == 2 and clock <= 120 and lead in [-2, -1]
