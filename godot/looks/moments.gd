extends RefCounted
## The real moments the final mockup shows, read by the real rules. The players' perks are the plan's lines (docs/simpler-game-plan.md,
## section 4), and their yards and chances are counted here until the real perks exist.

const Rules = preload("res://looks/old_play_rules.gd")
const Sample = preload("res://looks/sample.gd")

## face, name, position, trigger, line
const OFFENSE := [["close_up-iron_man", "IRON MAN", "O-LINE", "ALWAYS", "NEVER LOSES STAMINA"],
	["close_up-home_run", "HOME RUN", "RB", "ALWAYS", "+5% BIG PLAY"],
	["close_up-clutch", "CLUTCH", "QB", "4TH DOWN", "WINDOW +3 YARDS"],
	["close_up-wild_card", "WILD CARD", "WR", "NEW PLAY", "WINDOW +2 YARDS"]]
const DEFENSE := [["linebacker-last_stand", "LAST STAND", "D-LINE", "GOAL LINE", "RIVAL WINDOW -2 YARDS"],
	["linebacker-bruiser", "BRUISER", "LB", "RIVAL PLAY", "THEY LOSE 1 MORE BAR"],
	["linebacker-shapeshifter", "SHAPESHIFTER", "SAFETY", "NEW SCHEME", "STOPS 2 MORE YARDS"],
	["linebacker-ball_hawk", "BALL HAWK", "CB", "RIVAL PLAY", "+3% TURNOVER"]]


static func _perks(now: Dictionary) -> Dictionary:
	for card in now.hand:
		card.perk_on = card.family in [Rules.INSIDE_RUN, Rules.OUTSIDE_RUN] or (card.family == Rules.SHORT_PASS and now.down == 4) or (card.family == Rules.DEEP_PASS and now.last_play != Rules.DEEP_PASS)
		if card.family == Rules.OUTSIDE_RUN:
			card.big_play += 5
		elif card.perk_on and card.family != Rules.INSIDE_RUN:
			card.merge(Rules.pushed(card, card.push + (3 if card.family == Rules.SHORT_PASS else 2)), true)
	return now


static func offense() -> Dictionary:
	var now := Sample.moment()
	now.last_play = Rules.SHORT_PASS
	return _perks(now)


static func fourth_down() -> Dictionary:
	var state := {spot = 68, clock = 201, last_play = Rules.OUTSIDE_RUN, uses = 0, copies = 2}
	var hand := []
	for card in [[Rules.INSIDE_RUN, "", 8], [Rules.SHORT_PASS, "SWITCH", 7], [Rules.SHORT_PASS, "", 7], [Rules.DEEP_PASS, "FRESH LEGS", 6]]:
		hand.append(Rules.read_card(card[0], card[1], state, 50, 50, card[2], Rules.read_scheme(Rules.DEEP_PASS, false, 0)))
	return _perks({you = "OWLS", rival = "TREMORS", score = [7, 3], down = 4, to_go = 3, half = "1ST HALF", clock = "3:21", spot = 68, hand = hand,
		last_play = Rules.OUTSIDE_RUN, kicks = true, field_goal = KICK_CHANCE})

const KICK_CHANCE := 65  # 42 yards, by the game's own distances


## The end of a half: a field goal is a choice on any down in the last 2:00 (a punt still waits for 4th down).
static func late_kick() -> Dictionary:
	var state := {spot = 70, clock = 19, last_play = Rules.SHORT_PASS, uses = 0, copies = 2}
	var hand := []
	for card in [[Rules.OUTSIDE_RUN, "", 8], [Rules.SHORT_PASS, "LAST 2:00", 6], [Rules.DEEP_PASS, "", 7], [Rules.INSIDE_RUN, "", 8]]:
		hand.append(Rules.read_card(card[0], card[1], state, 50, 50, card[2], Rules.read_scheme(Rules.OUTSIDE_RUN, false, 0)))
	return _perks({you = "OWLS", rival = "TREMORS", score = [14, 10], down = 2, to_go = 6, half = "1ST HALF", clock = "0:19", spot = 70, hand = hand,
		last_play = Rules.SHORT_PASS, kicks = true, no_punt = true, field_goal = 69})


static func defense() -> Dictionary:
	var schemes := []
	for family in 4:
		var scheme := Rules.read_scheme(family, family == Rules.OUTSIDE_RUN, 0)
		scheme.power = 50
		scheme.perk_on = family != Rules.INSIDE_RUN  # they start far from the goal line
		scheme.extra = 2 if family == Rules.SHORT_PASS else 0
		scheme.stops += scheme.extra
		# what the rival's own play would do against it: their offense's power is no secret
		scheme.holds = Rules.read_card(family, "", {spot = 25, clock = 287, last_play = -1, uses = 0, copies = 2}, 70 if Rules.is_run(family) else 40, 50, 8, scheme)
		schemes.append(scheme)
	return {you = "OWLS", rival = "TREMORS", score = [14, 3], has_ball = 1, headline = "TREMORS BALL", half = "1ST HALF", clock = "4:47",
		spot = 75, down = 1, to_go = -10, schemes = schemes, labels = [["RUN HEAVY", true], ["BLITZ HEAVY", true]]}


static func defense_window() -> Dictionary:
	var now := defense()
	now.windows = true
	return now


static func touchdown() -> Dictionary:
	return {you = "OWLS", rival = "TREMORS", score = [13, 3], headline = "OWLS SCORE", half = "1ST HALF", clock = "4:47", spot = 102, down = 1, to_go = 0,
		result = {shout = "TOUCHDOWN!", who = OFFENSE[3], family = Rules.DEEP_PASS, from = 42, yards = "+58 YARDS", note = "BIG PLAY!", perk_on = true,
			buttons = [["KICK", "+1, ALWAYS GOOD"], ["GO FOR 2", "1 PLAY FROM THE 3"]]}}


## While the rival has the ball their plays run by themselves.
static func rival_drive() -> Dictionary:
	return {you = "OWLS", rival = "TREMORS", score = [14, 3], has_ball = 1, headline = "1ST & 10", half = "1ST HALF", clock = "3:27", spot = 49, down = 1, to_go = -10,
		drive = {who = DEFENSE[0], family = Rules.INSIDE_RUN, from = 64,
			plays = [["1ST & 10", Rules.INSIDE_RUN, "+2", "STOPPED!"], ["2ND & 8", Rules.SHORT_PASS, "+9", ""], ["1ST & 10", Rules.DEEP_PASS, "+15", "BEAT YOU"]]}}


static func take_ball() -> Dictionary:
	return {you = "OWLS", rival = "TREMORS", score = [14, 3], headline = "OWLS BALL", half = "1ST HALF", clock = "1:52", spot = 43, down = 1, to_go = 0,
		result = {shout = "STOPPED!", who = DEFENSE[0], family = Rules.INSIDE_RUN, from = 45, yards = "ONLY 2 YARDS", note = "THEY NEEDED 3 ON 4TH DOWN", defense = true,
			buttons = [["TAKE BALL", "AT YOUR 43"]]}}
