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

## One price for each kind, whatever its rarity and the week: rarer is stronger and unlocks later, never dearer.
const PRICES := {"UPGRADE": 2, "ASSISTANT": 4, "TRANSFER": 5, "BYE WEEK": 6, "NEW PLAY": 2, "SCHEME": 2, "CARD UPGRADE": 4, "REMOVE ONE CARD": 2, "CHALLENGE": 4}
## {kind: {name: rarity}}. A NEW PLAY without a name is a plain one.
const TABLE := {
	"UPGRADE": {
		"POWER": COMMON, "BIG PLAY": COMMON, "STAMINA": COMMON, "POWER 2": UNCOMMON, "BIG PLAY 2": UNCOMMON, "STAMINA 2": UNCOMMON, "TURNOVER": UNCOMMON,
		"POWER 3": RARE, "BIG PLAY 3": RARE, "STAMINA 3": RARE, "TURNOVER 2": RARE, "POWER 4": VERY_RARE, "BIG PLAY 4": VERY_RARE, "STAMINA 4": VERY_RARE, "TURNOVER 3": VERY_RARE,
	},
	"ASSISTANT": {
		"VERTICAL THREAT": COMMON, "GO-FOR-IT COACH": COMMON, "OPEN FIELD": COMMON, "BOMBS AWAY": COMMON, "IRON LUNGS": COMMON,
		"BALL-SECURITY CLINIC": UNCOMMON, "AIR SHOW": UNCOMMON, "FOURTH-QUARTER CONDITIONING": UNCOMMON, "RUN STUFFERS": UNCOMMON,
		"GROUND GAME": RARE, "BALANCED ATTACK": RARE, "PASS BLANKET": RARE,
		"TWO-MINUTE DRILL": VERY_RARE, "FRONT SEVEN FILM": VERY_RARE,
	},
	"TRANSFER": {"": RARE},
	"BYE WEEK": {"": VERY_RARE},
	"NEW PLAY": {
		"": COMMON, "REPEAT": UNCOMMON, "RED ZONE": UNCOMMON, "LAST 2:00": UNCOMMON, "SWITCH": RARE, "COPIES": RARE, "FRESH LEGS": RARE, "GROWS": VERY_RARE, "WEAR DOWN": VERY_RARE,
	},
	"SCHEME": {"": COMMON},
	"CARD UPGRADE": {"": RARE},
	"REMOVE ONE CARD": {"": COMMON},
	"CHALLENGE": {"": RARE},
}
## What a slot offers: first a kind, by these parts, among the kinds that have something to offer...
const ODDS := {
	"TEAM": {"UPGRADE": 6, "ASSISTANT": 3, "TRANSFER": 2, "BYE WEEK": 1},
	"PLAYBOOK": {"NEW PLAY": 6, "SCHEME": 3, "REMOVE ONE CARD": 1, "CARD UPGRADE": 1, "CHALLENGE": 1},
}
## ... then a rarity, all equally likely among those that are unlocked and have something. So is everything of that kind and rarity, but
## for one: stamina comes up half as often for a player who already tires slowly.
const SLOW_TO_TIRE := 0.5
const LINES := {
	"TRANSFER": "A STRONGER PLAYER TAKES ONE POSITION. ITS UPGRADES ARE LOST",
	"BYE WEEK": "SKIP THIS WEEK'S MATCH",
	"REMOVE ONE CARD": "TAKE 1 CARD OUT OF YOUR DECK",
	"CHALLENGE": "ONCE A MATCH: UNDO YOUR LAST PLAY OR MISSED FIELD GOAL",
}
const PICKS_A_CARD := ["REMOVE ONE CARD", "CARD UPGRADE"]


static func price(kind: String) -> int:
	return PRICES[kind]


static func rarity(kind: String, name := "") -> int:
	return TABLE[kind][name]


static func unlocked(which: int, week: int, playoffs: bool) -> bool:
	return playoffs or week >= UNLOCKS[which]
