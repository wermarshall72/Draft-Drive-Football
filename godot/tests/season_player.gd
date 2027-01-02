extends RefCounted
## Plays a whole run with one of the simulated players, and tells the story of what it did. It hands them only the season's "what a
## screen may show" functions, so nothing they do or say can be secret. A player decides in a match (choose) and around it (pick_heads,
## pick_player, shop).

const Season = preload("res://rules/season.gd")
const Match = preload("res://rules/match.gd")
const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Good = preload("res://tests/good_player.gd")
const New = preload("res://tests/new_player.gd")


## "good", "new", "good RUN" (a good one that keeps to one of its directions), or "good POWER" (one that favors a kind of upgrade).
static func who(words: String) -> RefCounted:
	return New.new() if words == "new" else Good.new(words.trim_prefix("good").strip_edges())


## Plays the whole run. "say" gets one line of the story at a time. Returns the AP it spent on each kind of thing, and the plays and
## cards it had when week 10's shop closed: {"UPGRADE": 33, ..., plays = 2, cards = 6}.
static func play(run, say: Callable, player: RefCounted) -> Dictionary:
	var spent := {}
	say.call("%s, %s" % [run.name, run.difficulty])
	while run.phase != Season.Phase.OVER:
		match run.phase:
			Season.Phase.HEADS: _pick_heads(run, say, player)
			Season.Phase.DRAFT: _draft(run, say, player)
			Season.Phase.SHOP: _shop(run, say, player, spent)
			Season.Phase.MATCH: _match(run, say, player)
	var season: Dictionary = run.season_view()
	say.call("\n%s. %d wins and %d losses in the season." % ([run.ending] + season.record))
	return spent


static func _do(run, what: String, with := []) -> Dictionary:
	var done: Dictionary = run.decide(what, with)
	assert(done.why == "", "%s %s: %s" % [what, with, done.why])
	return done


static func _pick_heads(run, say: Callable, player) -> void:
	say.call("\nHEAD COACHES")
	var offered: Array = run.heads_view()
	var picked: Array = player.pick_heads(offered)
	for i in 2:
		say.call("  %s: %s" % [picked[i], _line(offered[i].filter(func(one): return one.name == picked[i])[0])])
		say.call("    passed on %s and %s" % offered[i].map(func(one): return one.name).filter(func(name): return name != picked[i]))
	_do(run, "pick_heads", picked)
	say.call("\nDRAFT")


static func _line(one: Dictionary) -> String:  # a coach's or perk's trigger and what it does
	return "%s: %s" % [one.when, one.line] if one.when else one.line


static func _stats(who: Dictionary, defense: bool) -> String:
	return "%d power, %d stamina, %s %s" % [who.power, who.stamina, "%+d%%" % who.chance if who.chance else "normal", "takeaways" if defense else "big play"]


static func _draft(run, say: Callable, player) -> void:
	var view: Dictionary = run.draft_view()
	var at: int = player.pick_player(view)
	var others: Array = view.choices.map(func(one): return one.perk)
	var took: Dictionary = view.choices[at]
	others.remove_at(at)
	say.call("  %s: %s (%s), over %s and %s" % [view.position, took.perk, _stats(took, view.side == "defense"), others[0], others[1]])
	_do(run, "draft", [at])


# -- the shop --------------------------------------------------------------------------------


## What it is, in a few words, or with its whole line.
static func _named(offer: Dictionary, whole := true) -> String:
	match offer.kind:
		"ASSISTANT": return "assistant %s%s" % [offer.title, " (%s)" % _line(offer) if whole else ""]
		"TRANSFER": return "transfer %s%s" % [offer.title, " (%s)" % _stats(offer.player, offer.side == "defense") if whole else ""]
		"NEW CARD": return "%s card (%s)" % [offer.name, _line(offer)] if offer.special and whole else offer.name + " card" if offer.special else "%s %s card%s" % [offer.name if offer.name else "plain", offer.title, " (%s)" % offer.line if whole and offer.name else ""]
		"UPGRADE", "SCHEME": return "%s %s" % [offer.title, offer.line.to_lower()]
	return "%s%s" % [offer.title, " (%s)" % offer.line if whole else ""]


static func _say_offers(view: Dictionary, say: Callable) -> void:
	for section in view.sections:
		say.call("  %s: %s" % [section, "; ".join(view.sections[section].offers.map(func(one): return "%s, %d AP" % [_named(one, false), one.price]))])


static func _shop(run, say: Callable, player, spent: Dictionary) -> void:
	var view: Dictionary = run.shop_view()
	var season: Dictionary = view.season
	say.call("\n%s SHOP, %d AP%s" % [season.round_name if season.round_name else "WEEK %d" % season.week, view.ap, ". %s ITEMS UNLOCKED" % view.unlocked if view.unlocked else ""])
	say.call("  Next: %s, %s, %s. Offense power %s" % [view.rival.name, view.rival.labels[0][0], view.rival.labels[1][0],
		", ".join(range(4).map(func(family): return "%s %d" % [Rules.LEADS[family], view.rival.offense[family]]))])
	_say_offers(view, say)
	while true:
		view = run.shop_view()
		var choice: Array = player.shop(view)
		if choice[0] == "leave_shop":
			break
		_do(run, choice[0], choice[1])
		var on: String = view.sections[choice[1][0]].offers[choice[1][1]].kind if choice[0] == "buy" else choice[0]
		spent[on] = spent.get(on, 0) + view.ap - run.shop_view().ap
		match choice[0]:
			"buy": _say_bought(view, choice[1], say)
			"sell": say.call("  SOLD %s" % choice[1][0])
			"unlock_slot":
				var section: String = choice[1][0]
				say.call("  UNLOCKED another %s slot for %d AP: %s" % [section, view.sections[section].unlock_price, _named(run.shop_view().sections[section].offers[-1], false)])
			"next_day":
				say.call("  NEXT DAY for %d AP" % view.next_day_price)
				_say_offers(run.shop_view(), say)
	say.call("  Left with %d AP" % view.ap)
	if season.week == season.weeks and not season.playoff_round:
		spent.merge({plays = view.cards.filter(func(card): return card.effect != "").size(), cards = view.cards.size()})
	_do(run, "leave_shop")
	if view.bye:
		say.call("WEEK %d: BYE, no match" % season.week)


static func _say_bought(view: Dictionary, with: Array, say: Callable) -> void:
	var offer: Dictionary = view.sections[with[0]].offers[with[1]]
	var about := ""
	if offer.picks_a_card:
		var one: Dictionary = view.cards.filter(func(which): return which.id == with[2])[0]
		about = " on %s%s" % ["a " if one.effect else "a plain ", (one.effect + " " if one.effect else "") + (Rules.NAMES[one.family] if Perks.is_play(one) else "card")]
	elif offer.kind == "TRANSFER":
		about = ". Gone: %s%s" % [offer.replaces.perk, "".join(offer.loses.map(func(which): return ", and his %s%s" % [which.line.to_lower(), " x%d" % which.count if which.count > 1 else ""]))]
	say.call("  BOUGHT %s for %d AP%s" % [_named(offer), offer.price, about])


# -- the match -------------------------------------------------------------------------------


static func _match(run, say: Callable, player) -> void:
	while run.game.phase != Match.Phase.OVER:
		var choice: Array = player.choose(run.game)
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
