extends RefCounted
## What the shop sells: every price, rarity, and chance of being offered. Nothing else holds one. What an item does is in perks.gd.

enum { COMMON, UNCOMMON, RARE, VERY_RARE }
const RARITIES := ["COMMON", "UNCOMMON", "RARE", "VERY RARE"]
const UNLOCKS := [1, 3, 5, 7]  # the week whose shop first has each

const NEW_AP := 12  # each shop
const SLOTS := 4  # open in each section at the start...
const SLOT_COSTS := [4, 5]  # ... and what the next ones cost
const MOST_COACHES := 5
const LEAST_CARDS := 4

## {kind: {name: [rarity, price]}}
const TABLE := {
	"UPGRADE": {"POWER": [COMMON, 3], "STAMINA": [COMMON, 3], "BIG PLAY": [COMMON, 3], "TURNOVER": [COMMON, 3]},
	"ASSISTANT": {
		"VERTICAL THREAT": [COMMON, 3], "GO-FOR-IT COACH": [COMMON, 3], "OPEN FIELD": [COMMON, 3], "BOMBS AWAY": [COMMON, 3],
		"RUN STUFFERS": [COMMON, 3], "PASS BLANKET": [COMMON, 3], "IRON LUNGS": [COMMON, 3],
		"GROUND GAME": [UNCOMMON, 3], "BALANCED ATTACK": [UNCOMMON, 3], "BALL-SECURITY CLINIC": [UNCOMMON, 3], "AIR SHOW": [UNCOMMON, 3],
		"FOURTH-QUARTER CONDITIONING": [RARE, 4],
		"TWO-MINUTE DRILL": [VERY_RARE, 6], "FRONT SEVEN FILM": [VERY_RARE, 6],
	},
	"TRANSFER": {"": [RARE, 4]},
	"BYE WEEK": {"": [VERY_RARE, 6]},
	"PLAIN CARD": {"": [COMMON, 2]},
	"SPECIAL CARD": {
		"REPEAT": [COMMON, 2], "SWITCH": [COMMON, 2], "RED ZONE": [UNCOMMON, 2], "LAST 2:00": [UNCOMMON, 2],
		"GROWS": [RARE, 2], "COPIES": [RARE, 2], "WEAR DOWN": [VERY_RARE, 4], "FRESH LEGS": [VERY_RARE, 4],
	},
	"SCHEME": {"": [COMMON, 3]},
	"CARD UPGRADE": {"": [RARE, 4]},
	"REMOVE ONE CARD": {"": [COMMON, 2]},
	"CHALLENGE": {"": [RARE, 4]},
}
## The one rule: a slot first picks a kind, by these parts, among the kinds that have something to offer. Then everything of
## that kind is equally likely.
const ODDS := {
	"TEAM": {"UPGRADE": 6, "ASSISTANT": 3, "TRANSFER": 2, "BYE WEEK": 1},
	"PLAYBOOK": {"SPECIAL CARD": 4, "SCHEME": 3, "PLAIN CARD": 2, "REMOVE ONE CARD": 1, "CARD UPGRADE": 1, "CHALLENGE": 1},
}
const LINES := {
	"BYE WEEK": "SKIP THIS WEEK'S MATCH",
	"REMOVE ONE CARD": "TAKE 1 CARD OUT OF YOUR DECK",
	"CHALLENGE": "ONCE A MATCH: UNDO YOUR LAST PLAY OR MISSED FIELD GOAL",
}
const PICKS_A_CARD := ["REMOVE ONE CARD", "CARD UPGRADE"]


static func price(kind: String, name := "") -> int:
	return TABLE[kind][name][1]


static func rarity(kind: String, name := "") -> int:
	return TABLE[kind][name][0]


static func unlocked(which: int, week: int, playoffs: bool) -> bool:
	return playoffs or week >= UNLOCKS[which]
