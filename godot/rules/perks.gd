extends RefCounted
## Every perk is one row: when it works, what it moves, and how much. The same row changes the numbers and writes the
## words, so they can't disagree. A perk always works for its own player, whatever the scheme.

## name: [when, what it moves, how much]
const ROWS := {
	"IRON MAN": ["ALWAYS", "never_tired", 1], "HOME RUN": ["ALWAYS", "big_play", 5],
	"CLUTCH": ["4TH DOWN", "window", 3], "WILD CARD": ["NEW PLAY", "window", 2],
	"LAST STAND": ["GOAL LINE", "rival_window", -2], "BRUISER": ["RIVAL PLAY", "rival_bars", 1],
	"SHAPESHIFTER": ["NEW SCHEME", "stops", 2], "BALL HAWK": ["RIVAL PLAY", "rival_turnover", 3],
}
const GOAL_LINE_ZONE := 30  # yards: the rival is inside your 30


static func when(perk: String) -> String:
	return ROWS[perk][0]


static func line(perk: String) -> String:
	var by: int = ROWS[perk][2]
	match ROWS[perk][1]:
		"never_tired": return "NEVER LOSES STAMINA"
		"big_play": return "%+d%% BIG PLAY" % by
		"window": return "WINDOW %+d YARDS" % by
		"rival_window": return "RIVAL WINDOW %+d YARDS" % by
		"rival_bars": return "THEY LOSE %d MORE BAR" % by
		"stops": return "STOPS %d MORE YARDS" % by
		"rival_turnover": return "%+d%% TURNOVER" % by
	return ""


## "now" is {down, new_play, new_scheme, to_goal (the offense's yards to go for a touchdown)}, whichever matter.
static func counts(perk: String, now: Dictionary) -> bool:
	match when(perk) if perk else "NEVER":
		"ALWAYS", "RIVAL PLAY": return true
		"4TH DOWN": return now.get("down", 0) == 4
		"NEW PLAY": return now.get("new_play", false)
		"NEW SCHEME": return now.get("new_scheme", false)
		"GOAL LINE": return now.get("to_goal", 100) <= GOAL_LINE_ZONE
	return false


## How much this perk moves "what" right now: 0 when it doesn't count, or moves something else.
static func amount(perk: String, what: String, now: Dictionary) -> int:
	return ROWS[perk][2] if perk and ROWS[perk][1] == what and counts(perk, now) else 0
