extends RefCounted
## A simple simulated player for whole runs, and the story of what it did. It sees only what a screen would: it asks the
## season's "what a screen may show" functions, so nothing it says can be secret. Step 3 will make it shop better.

const Season = preload("res://rules/season.gd")
const Match = preload("res://rules/match.gd")
const Rules = preload("res://rules/play_rules.gd")
const Careful = preload("res://tests/careful.gd")

## Roughly how many more matches in 100 each wins (docs/plan-history.md, step 1). Two or three words of a plan, not a balance.
const WORTH := {
	"RUN HEAVY": 5.7, "PASS HEAVY": 4.9, "MANY PLAYS": 8.6, "SAME PLAY": 4.5, "4TH DOWN": 4.6, "BIG HAND": 5.9, "RUN WALL": 4.2, "PASS WALL": 5.5, "NEW DEFENSE": 3.6, "SAME DEFENSE": 0.8,
	"TAKEAWAYS": 9.0, "WEAR DOWN": 2.7, "TWO-MINUTE DRILL": 9.5, "FRONT SEVEN FILM": 8.7, "BALANCED ATTACK": 6.5, "GROUND GAME": 5.7, "PASS BLANKET": 4.8, "FOURTH-QUARTER CONDITIONING": 3.9,
	"AIR SHOW": 3.8, "BALL-SECURITY CLINIC": 3.8, "RUN STUFFERS": 3.4, "GO-FOR-IT COACH": 3.1, "OPEN FIELD": 1.6, "BOMBS AWAY": 1.5, "VERTICAL THREAT": 0.6, "IRON LUNGS": 0.3,
	"BALL HAWK": 4.4, "CLOSER": 2.8, "WILD CARD": 2.1, "SHAPESHIFTER": 1.9, "BRUISER": 1.6, "SURE HANDS": 1.6, "LAST STAND": 1.5, "CLUTCH": 1.3, "BROKEN RECORD": 1.2, "IRON MAN": 1.1, "HOME RUN": 1.0, "STUBBORN": 0.9,
	"POWER": 2.4, "TURNOVER": 2.3, "BIG PLAY": 0.9, "STAMINA": 0.7,
}
const KINDS := {"SCHEME": 1.2, "SPECIAL CARD": 0.8, "PLAIN CARD": 0.0, "REMOVE ONE CARD": 2.6, "CARD UPGRADE": 1.0, "CHALLENGE": 2.5}
const FIT := 1.5  # what suits its head coach is worth this much more
const LEAST := 0.4  # worth for each AP; nothing on offer reaches it: look at another day
const LIKES := {"RUN HEAVY": true, "PASS HEAVY": false, "RUN WALL": true, "PASS WALL": false}  # runs?


## Plays the whole run. "say" gets one line of the story at a time.
static func play(run, say: Callable) -> void:
	say.call("%s, %s" % [run.name, run.difficulty])
	while run.phase != Season.Phase.OVER:
		match run.phase:
			Season.Phase.HEADS: _pick_heads(run, say)
			Season.Phase.DRAFT: _draft(run, say)
			Season.Phase.SHOP: _shop(run, say)
			Season.Phase.MATCH: _match(run, say)
	var season: Dictionary = run.season_view()
	say.call("\n%s. %d wins and %d losses in the season." % ([run.ending] + season.record))


static func _do(run, what: String, with := []) -> Dictionary:
	var done: Dictionary = run.decide(what, with)
	assert(done.why == "", "%s %s: %s" % [what, with, done.why])
	return done


static func _pick_heads(run, say: Callable) -> void:
	say.call("\nHEAD COACHES")
	var picked := []
	for side in run.heads_view():
		side = side.duplicate()
		side.sort_custom(func(a, b): return WORTH[a.name] > WORTH[b.name])
		picked.append(side[0].name)
		say.call("  %s: %s" % [side[0].name, _line(side[0])])
		say.call("    passed on %s and %s" % [side[1].name, side[2].name])
	_do(run, "pick_heads", picked)
	say.call("\nDRAFT")


static func _line(one: Dictionary) -> String:  # a coach's or perk's trigger and what it does
	return "%s: %s" % [one.when, one.line] if one.when else one.line


static func _stats(who: Dictionary, defense: bool) -> String:
	return "%d power, %s stamina, %s %s" % [who.power, who.stamina.to_lower(), "%+d%%" % who.chance if who.chance else "normal", "takeaways" if defense else "big play"]


static func _draft(run, say: Callable) -> void:
	var view: Dictionary = run.draft_view()
	var worth: Array = view.choices.map(func(one): return WORTH[one.perk] + (one.power - 50) * 0.24 + one.chance * 0.5 + {GOOD = 0.7, NORMAL = 0.0, BAD = -1.3}[one.stamina])
	var at := worth.find(worth.max())
	var others: Array = view.choices.map(func(one): return one.perk)
	var took: Dictionary = view.choices[at]
	others.remove_at(at)
	say.call("  %s: %s (%s), over %s and %s" % [view.position, took.perk, _stats(took, view.side == "defense"), others[0], others[1]])
	_do(run, "draft", [at])


# -- the shop --------------------------------------------------------------------------------


static func _fits(view: Dictionary, family: int, defense: bool) -> float:
	var coach: String = view.heads[1 if defense else 0]
	return FIT if family >= 0 and LIKES.has(coach) and LIKES[coach] == Rules.is_run(family) else 1.0


## What an offer is worth to it for each AP.
static func _worth(view: Dictionary, offer: Dictionary) -> float:
	var worth: float = KINDS.get(offer.kind, WORTH.get(offer.name, 0.0))
	var defense: bool = offer.side == "defense" or offer.kind == "SCHEME"
	match offer.kind:
		"TRANSFER":
			var old: Dictionary = offer.replaces
			worth = WORTH[offer.player.perk] - WORTH[old.perk] + (offer.player.power - old.now) * 0.24 + (offer.player.chance - old.chance) * 0.5
			for one in offer.loses:
				worth -= 0.0 if one.name == "POWER" else one.count * WORTH[one.name]
		"BYE WEEK": worth = 9.0 if view.season.losses_left == 1 else 0.0
		"SPECIAL CARD", "PLAIN CARD": worth = worth if view.cards.size() < 10 else 0.0
	return worth * _fits(view, offer.family, defense) / offer.price


## The card to upgrade is one its coach likes; the card to remove is a plain one he doesn't.
static func _card(view: Dictionary, kind: String) -> int:
	var remove := kind == "REMOVE ONE CARD"
	var all: Array = view.cards.filter(func(card): return remove or not card.upgrades)
	var worth := all.map(func(card): return _fits(view, card.family, false) + (1.0 if card.effect else 0.0) + card.upgrades.size())
	return all[worth.find(worth.min() if remove else worth.max())].id


## What it is, in a few words, or with its whole line.
static func _named(offer: Dictionary, whole := true) -> String:
	match offer.kind:
		"ASSISTANT": return "assistant %s%s" % [offer.title, " (%s)" % _line(offer) if whole else ""]
		"TRANSFER": return "transfer %s%s" % [offer.title, " (%s)" % _stats(offer.player, offer.side == "defense") if whole else ""]
		"PLAIN CARD": return offer.title + " card"
		"SPECIAL CARD": return "%s %s card%s" % [offer.name, offer.title, " (%s)" % offer.line if whole else ""]
		"UPGRADE", "SCHEME": return "%s %s" % [offer.title, offer.line.to_lower()]
	return "%s%s" % [offer.title, " (%s)" % offer.line if whole else ""]


static func _say_offers(view: Dictionary, say: Callable) -> void:
	for section in view.sections:
		say.call("  %s: %s" % [section, "; ".join(view.sections[section].offers.map(func(one): return "%s, %d AP" % [_named(one, false), one.price]))])


static func _shop(run, say: Callable) -> void:
	var view: Dictionary = run.shop_view()
	var season: Dictionary = view.season
	say.call("\n%s SHOP, %d AP%s" % [season.round_name if season.round_name else "WEEK %d" % season.week, view.ap, ". %s ITEMS UNLOCKED" % view.unlocked if view.unlocked else ""])
	say.call("  Next: %s, %s, %s. Offense power %s" % [view.rival.name, view.rival.labels[0][0], view.rival.labels[1][0],
		", ".join(range(4).map(func(family): return "%s %d" % [Rules.LEADS[family], view.rival.offense[family]]))])
	_say_offers(view, say)
	while true:
		view = run.shop_view()
		var best := []
		var most := LEAST
		for section in view.sections:
			var offers: Array = view.sections[section].offers
			for slot in offers.size():
				if not offers[slot].why and _worth(view, offers[slot]) > most:
					most = _worth(view, offers[slot])
					best = [section, slot]
		if best:
			var offer: Dictionary = view.sections[best[0]].offers[best[1]]
			var card: int = _card(view, offer.kind) if offer.picks_a_card else -1
			_do(run, "buy", best + [card])
			var about := ""
			if offer.picks_a_card:
				var one: Dictionary = view.cards.filter(func(which): return which.id == card)[0]
				about = " on %s%s" % ["a " if one.effect else "a plain ", (one.effect + " " if one.effect else "") + Rules.NAMES[one.family]]
			elif offer.kind == "TRANSFER":
				about = ". Gone: %s%s" % [offer.replaces.perk, "".join(offer.loses.map(func(which): return ", and his %s%s" % [which.line.to_lower(), " x%d" % which.count if which.count > 1 else ""]))]
			say.call("  BOUGHT %s for %d AP%s" % [_named(offer), offer.price, about])
			continue
		var section := "TEAM" if view.sections.TEAM.locked else "PLAYBOOK"
		var price: int = view.sections[section].unlock_price
		if price and season.week <= 6 and view.ap >= price + 3:
			_do(run, "unlock_slot", [section])
			say.call("  UNLOCKED another %s slot for %d AP: %s" % [section, price, _named(run.shop_view().sections[section].offers[-1], false)])
		elif view.ap >= view.next_day_price + 3:
			_do(run, "next_day")
			say.call("  NEXT DAY for %d AP" % view.next_day_price)
			_say_offers(run.shop_view(), say)
		else:
			break
	say.call("  Left with %d AP" % view.ap)
	_do(run, "leave_shop")
	if view.bye:
		say.call("WEEK %d: BYE, no match" % season.week)


# -- the match -------------------------------------------------------------------------------


static func _match(run, say: Callable) -> void:
	while run.game.phase != Match.Phase.OVER:
		var choice := Careful.choose(run.game)
		_do(run, choice[0], choice[1])
	_do(run, "finish_match")
	var season: Dictionary = run.season_view()
	var last: Dictionary = season.history[-1]
	var said := "%s the %s, %d to %d" % ["BEAT" if last.result == "WIN" else "LOST to", last.rival, last.score[0], last.score[1]]
	if last.playoff_round:
		say.call("%s: %s" % [Season.ROUNDS[last.playoff_round - 1], said])
		var through: Array = season.bracket[last.playoff_round - 1].map(func(one): return one.filter(func(who): return who.won)[0]).filter(func(who): return not who.you).map(func(who): return "#%d %s" % [who.seed, who.name])
		if through:
			say.call("  Also through: " + ", ".join(through))
	else:
		say.call("WEEK %d: %s. %d-%d" % ([last.week, said] + season.record))
		if last.week == season.weeks and season.bracket:
			_say_field(season, say)


static func _say_field(season: Dictionary, say: Callable) -> void:
	say.call("\nTHE PLAYOFFS")
	for one in season.bracket[0]:
		say.call("  #%d %s against #%d %s" % [one[0].seed, one[0].name, one[1].seed, one[1].name])
