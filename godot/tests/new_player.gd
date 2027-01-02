extends RefCounted
## A new simulated player: careful in a match, but without a plan. It ignores stamina, hardly buys plays, and buys whatever looks good
## by itself. The gap between it and good_player.gd is what knowing the game is worth.

const Rules = preload("res://rules/play_rules.gd")
const Careful = preload("res://tests/careful.gd")
const Perks = preload("res://rules/perks.gd")

const HEADS := {"MANY PLAYS": 8.6, "TAKEAWAYS": 9.0, "BIG HAND": 5.9, "RUN HEAVY": 5.7, "PASS WALL": 5.5, "PASS HEAVY": 4.9, "4TH DOWN": 4.6, "SAME PLAY": 4.5, "RUN WALL": 4.2, "NEW DEFENSE": 3.6, "WEAR DOWN": 2.7, "SAME DEFENSE": 0.8}
const COACHES := [3.0, 4.5, 6.0, 8.0]  # by rarity: rarer looks better
const UPGRADES := {"POWER": 1.0, "TURNOVER": 1.2, "BIG PLAY": 0.9, "STAMINA": 0.9}  # ... and a bigger size is worth that many times more
const KINDS := {"SCHEME": 1.2, "REMOVE ONE CARD": 2.6, "CARD UPGRADE": 1.0}
const RARITIES := ["COMMON", "UNCOMMON", "RARE", "VERY RARE"]
const FIT := 1.5  # what suits its head coach is worth this much more
const LEAST := 0.4  # worth for each AP; nothing on offer reaches it: look at another day
const LIKES := {"RUN HEAVY": true, "PASS HEAVY": false, "RUN WALL": true, "PASS WALL": false}  # runs?


static func choose(made) -> Array:
	return Careful.choose(made)


func pick_heads(offered: Array) -> Array:
	return offered.map(func(side):
		var worth: Array = side.map(func(one): return HEADS[one.name])
		return side[worth.find(worth.max())].name)


func pick_player(view: Dictionary) -> int:
	var worth: Array = view.choices.map(func(one): return (one.power - 50) * 0.24 + one.chance * 0.5 + (one.stamina - 50) * 0.1)
	return worth.find(worth.max())


static func _fits(view: Dictionary, family: int, defense: bool) -> float:
	var coach: String = view.heads[1 if defense else 0]
	return FIT if family >= 0 and LIKES.has(coach) and LIKES[coach] == Rules.is_run(family) else 1.0


static func _upgrade(name: String) -> float:
	var words := name.rsplit(" ", true, 1)
	var size := words[-1].to_int()
	return UPGRADES[words[0] if size else name] * maxi(1, size)


## What an offer is worth to it for each AP.
static func _worth(view: Dictionary, offer: Dictionary) -> float:
	var worth: float = KINDS.get(offer.kind, 0.0)
	match offer.kind:
		"UPGRADE": worth = _upgrade(offer.name)
		"ASSISTANT": worth = COACHES[RARITIES.find(offer.rarity)]
		"TRANSFER":
			var old: Dictionary = offer.replaces
			worth = (offer.player.power - old.now) * 0.24 + (offer.player.chance - old.chance) * 0.5
			for one in offer.loses:
				worth -= 0.0 if one.name.begins_with("POWER") else one.count * _upgrade(one.name)
		"BYE WEEK": worth = 9.0 if view.season.losses_left == 1 else 0.0
		"NEW CARD": worth = 0.8 if offer.name and view.cards.size() < 10 else 0.0
	return worth * _fits(view, offer.family, offer.side == "defense" or offer.kind == "SCHEME") / offer.price


## The card to upgrade is one its coach likes; the card to remove is a plain one he doesn't.
static func _card(view: Dictionary, kind: String) -> int:
	var remove := kind == "REMOVE ONE CARD"
	var all: Array = view.cards.filter(func(card): return Perks.is_play(card) and (remove or not card.upgrades))
	var worth := all.map(func(card): return _fits(view, card.family, false) + (1.0 if card.effect else 0.0) + card.upgrades.size())
	return all[worth.find(worth.min() if remove else worth.max())].id


## The next thing to do in the shop, as [name, what with].
func shop(view: Dictionary) -> Array:
	var best := []
	var most := LEAST
	for section in view.sections:
		var offers: Array = view.sections[section].offers
		for slot in offers.size():
			if not offers[slot].why and not (offers[slot].kind == "CARD UPGRADE" and view.cards.all(func(card): return card.upgrades or not Perks.is_play(card))) and _worth(view, offers[slot]) > most:
				most = _worth(view, offers[slot])
				best = ["buy", [section, slot, _card(view, offers[slot].kind) if offers[slot].picks_a_card else -1]]
	if best:
		return best
	var section := "TEAM" if view.sections.TEAM.locked else "PLAYBOOK"
	var price: int = view.sections[section].unlock_price
	if price and view.season.week <= 6 and view.ap >= price + 3:
		return ["unlock_slot", [section]]
	return ["next_day", []] if view.ap >= view.next_day_price + 3 else ["leave_shop", []]
