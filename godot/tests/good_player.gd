extends RefCounted
## A good simulated player: its next decision, as [name, what with]. In a match it starts from the careful one, and also looks one play
## ahead: who gets tired, and what its coaches, perks, and cards would make of the next play, or of its next scheme. In the shop it
## picks a direction from its coaches and players, and buys what suits that best for the AP.
## It uses only what a person can see: its own team, what the screens show, the windows on its cards, and the rival's past plays.

const Rules = preload("res://rules/play_rules.gd")
const Match = preload("res://rules/match.gd")
const Ai = preload("res://rules/rival_ai.gd")
const Perks = preload("res://rules/perks.gd")
const Items = preload("res://rules/shop_items.gd")
const Careful = preload("res://tests/careful.gd")

const NEXT := 0.4  # what the next play counts, against this one
const NEXT_SCHEME := 0.35  # yards each yard on the next scheme is worth now
const SECOND := 0.03  # yards a second of clock is worth late in a half
const NEXT_DRIVE := 0.5
const DRIVE_PLAYS := 5  # about how many plays a rival runs in a drive, and his leader tires on each
const YOU := 0
## Points a play must have cost to be worth the last Challenge: in the first half, in the second, and with little time left. With another one still unused, SPARE of that.
const ENOUGH := [1.0, 0.8, 0.6]
const SPARE := 0.6
const DOWN := 0.5  # points each down is worth
const ENDING := 180


static func choose(made) -> Array:
	if made.can_challenge() and _wants_back(made):
		return ["play", [made.ready_specials()[0].id]]
	if made.phase == Match.Phase.SCHEME:
		return ["choose_scheme", [_scheme(made)]]
	var plain: Array = Careful.choose(made)
	if plain[0] != "play":
		return plain
	var hand: Array = made.plays()
	var own := _own(made)
	var seen := {}  # how much better or worse each play in hand is than its own numbers say: a person sees that in its window
	for i in hand.size():
		seen[hand[i].family] = Ai.surprise(_blind(made, own[i]), roundi(Ai.average(hand[i])))
	var worth := range(hand.size()).map(func(i): return _worth(made, hand[i], i, seen))
	return ["play", [hand[worth.find(worth.max())].id]]


static func _own(made) -> Array:
	return made._teams[YOU].hand.filter(Perks.is_play)


## Whether the last play cost enough points to spend a Challenge on. One in hand takes a play's spot, and one left over is worth nothing, so less is enough later on, and with another in the deck.
static func _wants_back(made) -> bool:
	var was: Dictionary = made._undo
	var now: float = made.score[YOU] - was.score[YOU] + (_drive_worth(made.spot, made.down, made.to_go) if made.phase == Match.Phase.OFFENSE else -_drive_worth(made.spot, 1, 10) if made.phase == Match.Phase.SCHEME else 0.0)
	var team = made._teams[YOU]
	var unused: int = (team.draw + team.hand + team.discard).filter(func(card): return not Perks.is_play(card) and not team.is_used_up(card)).size()
	return _drive_worth(was.spot, was.down, was.to_go) - now >= (ENOUGH[0] if made.half == 1 else ENOUGH[1] if made.clock > ENDING else ENOUGH[2]) * (SPARE if unused > 1 else 1.0)


## About how many points a drive is worth from here.
static func _drive_worth(spot: int, down: int, to_go: int) -> float:
	return 0.3 + 0.055 * spot - DOWN * (down - 1) - 0.06 * (to_go - 10)


## The card by its own numbers alone. Remembered for the match, because the same few come up again and again.
static var _known := {}
static var _match := 0


static func _blind(made, card: Dictionary) -> Dictionary:
	if _match != made.get_instance_id():
		_match = made.get_instance_id()
		_known = {}
	var team = made._teams[YOU]
	var key := [card.id, team.uses.get(card.id, 0), team.offense_left[card.family], team.plays[-1] if team.plays else -1, card.family in team.plays, made.down == 4, made.spot >= Perks.RED_ZONE_START, made.clock <= Match.LATE]
	if not _known.has(key):
		_known[key] = made._read_card(YOU, card, true)
	return _known[key]


static func _worth(made, card: Dictionary, at: int, seen: Dictionary) -> float:
	var own: Dictionary = _blind(made, _own(made)[at]).inside
	var worth: float = Careful._worth(made, card) + NEXT_SCHEME * own.next_scheme + NEXT * _ahead(made, card, at, seen)
	if made.clock <= 180 and made.half < Match.OVERTIME:
		worth += SECOND * card.seconds * (1 if made.half == 2 and made.score[0] > made.score[1] else -1)
	return worth


## What the best next play would gain once this one is run: the cards that stay, and an average draw.
static func _ahead(made, card: Dictionary, at: int, seen: Dictionary) -> float:
	var team = made._teams[YOU]
	var was := [team.plays, team.offense_left, team.uses, made.down, made.to_go]
	team.plays = team.plays + [card.family]
	team.offense_left = range(4).map(func(family): return mini(Rules.FULL, team.offense_left[family] + Rules.SNAP_REST) if family != card.family else team.offense_left[family] - card.uses)
	team.uses = team.uses.duplicate()
	team.uses[card.id] = team.uses.get(card.id, 0) + 1
	var left: int = made.to_go - roundi(Ai.average(card))
	made.down = 1 if left <= 0 or made.down == 4 else made.down + 1
	made.to_go = 10 if left <= 0 else left
	var known := {}
	var gain := func(one: Dictionary) -> float:
		if not known.has(one.id):
			var read := _blind(made, one)
			known[one.id] = Careful._worth(made, Rules.pushed(read, read.inside.matchup + seen.get(one.family, 0)))
		return known[one.id]
	var best := -INF
	var own := _own(made)
	for i in own.size():
		if i != at:
			best = maxf(best, gain.call(own[i]))
	var pile: Array = team.draw if team.draw else team.discard.filter(func(one): return not team.is_used_up(one)) + [own[at]]
	if best == -INF:  # with no other play in hand, one comes for sure
		pile = own.slice(at, at + 1) + pile.filter(Perks.is_play)
	var sum := 0.0
	for one in pile:
		sum += maxf(best, gain.call(one)) if Perks.is_play(one) else best
	team.plays = was[0]
	team.offense_left = was[1]
	team.uses = was[2]
	made.down = was[3]
	made.to_go = was[4]
	return sum / pile.size()


## The scheme that saves the most now, and leaves the best one for the next drive: whoever leads this one tires play by play, and the others rest.
## A leader counts as he will be halfway through a usual drive.
static func _scheme(made) -> int:
	var team = made._teams[YOU]
	var plays := Careful.often(made)
	var left: Array = team.defense_left
	var worth := func(family: int, before: Array, same: bool) -> float:
		team.defense_left = before.duplicate()
		for i in DRIVE_PLAYS / 2:
			team.defense_left[family] -= made._read_scheme(YOU, family, same).uses
		var scheme: Dictionary = made._read_scheme(YOU, family, same)
		team.defense_left = left
		var made_up: float = Careful.saves(scheme, plays)
		var now: Dictionary = made._now(YOU, 1 - YOU)
		now.same_scheme = same
		for play in 4:  # what his perk and the coaches take off their window
			made_up -= plays[play] * Perks.total(team.defense_effects(family, play, now), "window")
		return made_up
	var all: Array = made.schemes()
	var ends: bool = made.clock <= Match.LATE and made.half < Match.OVERTIME  # everyone is full again after the half
	var total := all.map(func(scheme):
		var now: float = worth.call(scheme.family, left, scheme.same)
		if ends:
			return now
		var after: Array = range(4).map(func(f): return maxi(0, left[f] - DRIVE_PLAYS * scheme.uses) if f == scheme.family else mini(Rules.FULL, left[f] + Rules.BAR))
		return now + NEXT_DRIVE * Rules.FAMILIES.map(func(f): return worth.call(f, after, f == scheme.family)).max())
	return total.find(total.max())


# -- the run ---------------------------------------------------------------------------------

## About how many more matches in 100 each wins (docs/plan-history.md, steps 3 and 4D-1B): what someone who has played a lot would feel.
const WORTH := {
	"RUN HEAVY": 6.5, "PASS HEAVY": 6.1, "MANY PLAYS": 5.2, "SAME PLAY": 5.1, "4TH DOWN": 5.2, "BIG HAND": 7.5, "RUN WALL": 4.5, "PASS WALL": 4.0, "NEW DEFENSE": 6.0, "SAME DEFENSE": 7.0, "TAKEAWAYS": 5.0, "WEAR DOWN": 4.5,
	"TWO-MINUTE DRILL": 7.5, "FRONT SEVEN FILM": 6.5, "FOURTH-QUARTER CONDITIONING": 4.5, "IRON LUNGS": 6.0, "GO-FOR-IT COACH": 3.8, "GROUND GAME": 6.5, "BALANCED ATTACK": 7.2, "VERTICAL THREAT": 3.2, "OPEN FIELD": 3.0,
	"BOMBS AWAY": 3.2, "BALL-SECURITY CLINIC": 6.5, "AIR SHOW": 4.5, "RUN STUFFERS": 5.0, "PASS BLANKET": 6.7,
	"CLUTCH": 1.4, "BROKEN RECORD": 1.5, "WILD CARD": 2.4, "IRON MAN": 2.9, "HOME RUN": 2.0, "SURE HANDS": 1.8, "CLOSER": 3.5, "LAST STAND": 2.2, "BALL HAWK": 2.0, "BRUISER": 2.2, "STUBBORN": 4.5, "SHAPESHIFTER": 0.8,
}
const CARDS := {"": 0.0, "REPEAT": 0.8, "RED ZONE": 1.1, "LAST 2:00": 0.8, "SWITCH": 2.2, "COPIES": 1.3, "FRESH LEGS": 2.2, "GROWS": 3.0, "WEAR DOWN": 2.9}
const TEN_POWER := {offense = 2.7, defense = 2.5}
const PERCENT := {offense = 0.17, defense = 0.95}  # each 1% of big play, or of turnover
const TEN_STAMINA := {offense = 1.1, defense = 1.5}
const SCHEME := 1.1
const TRIM := 3.0  # one card fewer
const THICK := 0.6  # one card more, past 8
const UPGRADED := 1.4
const CHALLENGE := [7.0, 3.4, 2.6]  # measured: the first one in the deck, the second, and any after
## How much each play's player matters to it, then its defense. "ONE LB" puts nearly everything into that player, and "TWO LB CB" into those two.
const DIRECTIONS := {
	"RUN": [1.5, 1.5, 0.6, 0.6, 1.0], "PASS": [0.6, 0.6, 1.5, 1.5, 1.0], "BALANCED": [1.0, 1.0, 1.0, 1.0, 1.0], "DEFENSE": [0.8, 0.8, 0.8, 0.8, 1.3],
	"ONE INSIDE RUN": [3.0, 0.3, 0.3, 0.3, 0.5], "ONE OUTSIDE RUN": [0.3, 3.0, 0.3, 0.3, 0.5], "ONE SHORT PASS": [0.3, 0.3, 3.0, 0.3, 0.5], "ONE DEEP PASS": [0.3, 0.3, 0.3, 3.0, 0.5],
}
const FAVORITES := {"POWER": ["power"], "BIG PLAY": ["big_play"], "TURNOVER": ["turnover"], "STAMINA": ["stamina"]}  # upgrades a player can favor, by what they move
const FAVORED := [0.3, 3.0]  # what its other upgrades count, and its favorites
const SAME_TRIGGER := 1.3
const AGAINST := {"SAME PLAY AGAIN": ["FIRST USE THIS DRIVE", "SWITCH"], "FIRST USE THIS DRIVE": ["SAME PLAY AGAIN"], "USED LAST DRIVE": ["NOT USED LAST DRIVE"], "NOT USED LAST DRIVE": ["USED LAST DRIVE"]}
const LEAST := [0.35, 0.5, 0.65, 0.75]  # worth for each AP, by the rarities unlocked: with nothing that good, look at another day

var direction := ""
var favorite := ""  # one of FAVORITES, or "": a mix
var heads := []


## A direction given here is kept; otherwise it picks one. A favorite kind of upgrade is what it buys whenever it can.
func _init(which := "") -> void:
	if FAVORITES.has(which):
		favorite = which
	else:
		direction = which


func pick_heads(offered: Array) -> Array:
	heads = offered.map(func(side):
		var names: Array = side.map(func(one): return one.name)
		var worth := names.map(func(name): return WORTH[name] * _suits(Perks.HEAD, name))
		return names[worth.find(worth.max())])
	if not direction:
		direction = {"RUN HEAVY": "RUN", "PASS HEAVY": "PASS"}.get(heads[0], "BALANCED")
	return heads


func pick_player(view: Dictionary) -> int:
	var worth: Array = view.choices.map(func(one): return _player(one, view.side, view.family, 1.0))
	return worth.find(worth.max())


## How much each of the eight matters, offense first.
func _how() -> Array:
	var names: Array = Rules.LEADS + Rules.DEFENDERS
	var named := names.filter(func(one): return one in direction.split(" "))
	if named and direction.begins_with("MIX "):  # all four on offense alike, and every defender's upgrade into these
		return [1.0, 1.0, 1.0, 1.0] + Rules.DEFENDERS.map(func(one): return 4.0 / named.size() if one in named else 0.1)
	if named:
		return names.map(func(one): return 6.0 / named.size() if one in named else 0.3)
	var how: Array = DIRECTIONS[direction if direction else "BALANCED"]
	return how.slice(0, 4) + [how[4], how[4], how[4], how[4]]


## How much a row's plays and trigger go with its direction and head coaches.
func _suits(kind: String, name: String) -> float:
	var row: Array = Perks.rows(kind, name)[0]
	var how := _how()
	var suits: float = how.slice(4).reduce(func(a, b): return a + b) / 4 if Perks.for_defense(kind, name) else (how[0] + how[1]) / 2 if row[1] == "RUN" else (how[2] + how[3]) / 2 if row[1] == "PASS" else how[3] if row[1] == "DEEP PASS" else 1.0
	for coach in heads:
		var when: String = Perks.rows(Perks.HEAD, coach)[0][0]
		if when != "ALWAYS" and coach != name:
			suits *= SAME_TRIGGER if when == row[0] else 1 / SAME_TRIGGER if row[0] in AGAINST.get(when, []) else 1.0
	return suits


func _counts(side: String, family: int) -> float:
	return _how()[family + (4 if side == "defense" else 0)]


func _player(who: Dictionary, side: String, family: int, bought: float) -> float:
	var stamina: float = (100 if who.perk == "IRON MAN" else who.stamina) / 10.0 * TEN_STAMINA[side]
	return (who.power * bought / 10 * TEN_POWER[side] + who.chance * PERCENT[side] + stamina) * _counts(side, family) + WORTH[who.perk] * _suits(Perks.PERK, who.perk) * _counts(side, family)


## What a deck is worth: strong plays, weighted by its direction, and few enough cards to find them.
func _deck(all: Array) -> float:
	var cards := all.filter(Perks.is_play)
	var sum := 0.0
	for i in all.size() - cards.size():
		sum += CHALLENGE[mini(i, 2)] * cards.size() / 8
	for card in cards:
		sum += (CARDS[card.effect] * (_suits(Perks.CARD, card.effect) if card.effect else 1.0) + UPGRADED * card.upgrades.size() + 1.5) * _counts("offense", card.family)
	return sum * 8 / cards.size() - (TRIM * (cards.size() - 8) if cards.size() < 8 else THICK * (cards.size() - 8))


## What an offer adds, in matches out of 100.
func _offer(view: Dictionary, offer: Dictionary) -> float:
	var rival: float = 1.0  # a little more against what this week's rival likes
	if offer.family >= 0 and (offer.side == "defense" or offer.kind == "SCHEME"):
		rival = 1.15 if Rules.is_run(offer.family) == view.rival.labels[0][1] else 0.9
	match offer.kind:
		"UPGRADE":
			var row: Array = Perks.rows(Perks.DEFENDER if offer.side == "defense" else Perks.PLAYER, offer.name)[0]
			var worth := _row_worth(row, offer.side)
			if favorite:
				worth *= FAVORED[int(row[2] in FAVORITES[favorite])]
			return worth * _counts(offer.side, offer.family) * rival
		"ASSISTANT": return WORTH[offer.name] * _suits(Perks.ASSISTANT, offer.name)
		"SCHEME": return SCHEME * _counts("defense", offer.family) * rival
		"NEW CARD": return _deck(view.cards + [{effect = offer.name, family = offer.family, upgrades = []}]) - _deck(view.cards)
		"REMOVE ONE CARD", "CARD UPGRADE": return _after(view, offer.kind, _card(view, offer.kind)) - _deck(view.cards)
		"BYE WEEK": return 12.0 if view.season.losses_left == 1 and view.season.week >= 8 else 0.0
		"TRANSFER":
			var old: Dictionary = offer.replaces.duplicate()
			var lost := 0.0
			for one in offer.loses:
				var row: Array = Perks.rows(Perks.DEFENDER if offer.side == "defense" else Perks.PLAYER, one.name)[0]
				lost += one.count * _row_worth(row, offer.side)
			return _player(offer.player, offer.side, offer.family, 1.0) - _player(old, offer.side, offer.family, 1.0) - lost * _counts(offer.side, offer.family)
	return 0.0


static func _row_worth(row: Array, side: String) -> float:
	match row[2]:
		"power": return row[3] / 10.0 * TEN_POWER[side]
		"stamina": return row[3] / 10.0 * TEN_STAMINA[side]
	return row[3] * PERCENT[side]


func _after(view: Dictionary, kind: String, id: int) -> float:
	var cards: Array = view.cards.duplicate(true)
	for card in view.cards:
		if card.id == id:
			if kind == "REMOVE ONE CARD":
				cards.erase(card)
			else:
				cards[view.cards.find(card)].upgrades = ["WINDOW"]
	return _deck(cards)


## The best card to take out or upgrade. It keeps at least one run and one pass, whatever its direction.
func _card(view: Dictionary, kind: String) -> int:
	var all: Array = view.cards.filter(func(card): return Perks.is_play(card) and (kind == "REMOVE ONE CARD" or not card.upgrades))
	var worth := all.map(func(card):
		var last: bool = view.cards.filter(func(one): return one.family == card.family).size() == 1 and not direction.begins_with("ONE")
		return _after(view, kind, card.id) - (3.0 if last and kind == "REMOVE ONE CARD" else 0.0))
	return all[worth.find(worth.max())].id


## The next thing to do in the shop, as [name, what with].
func shop(view: Dictionary) -> Array:
	var unlocked := Items.UNLOCKS.filter(func(week): return view.season.week >= week).size()
	var most: float = LEAST[unlocked - 1]
	var best := []
	var weakest := ""  # of its coaches, when it has no room
	if view.coaches.size() == view.most_coaches:
		var worth: Array = view.coaches.map(func(one): return WORTH[one.name] * _suits(Perks.ASSISTANT, one.name))
		weakest = view.coaches[worth.find(worth.min())].name
	for section in view.sections:
		var offers: Array = view.sections[section].offers
		for slot in offers.size():
			var offer: Dictionary = offers[slot]
			var swap: bool = weakest != "" and offer.kind == "ASSISTANT" and not offer.bought
			if offer.why and not swap or offer.kind == "CARD UPGRADE" and view.cards.all(func(card): return card.upgrades or not Perks.is_play(card)):
				continue
			var price: int = offer.price - (view.coaches[0].sell if swap else 0)
			var worth: float = _offer(view, offer) - (WORTH[weakest] * _suits(Perks.ASSISTANT, weakest) if swap else 0.0)
			if price <= view.ap and worth / price > most:
				most = worth / price
				best = ["sell", [weakest]] if swap else ["buy", [section, slot, _card(view, offer.kind) if offer.picks_a_card else -1]]
	if best:
		return best
	var section := "TEAM" if view.sections.TEAM.locked else "PLAYBOOK"
	var price: int = view.sections[section].unlock_price
	if price and view.season.week <= 6 and view.ap >= price + 3:
		return ["unlock_slot", [section]]
	return ["next_day", []] if view.ap >= view.next_day_price + 3 else ["leave_shop", []]
