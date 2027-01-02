extends SceneTree
## Cards that aren't plays. CHALLENGE, the only one: where it can be, when it can be played, and that nothing about the deck or the rival slips out.
## test_rules.gd checks that it puts everything back.   Godot --headless --path godot --script tests/test_special_cards.gd

const Match = preload("res://rules/match.gd")
const Season = preload("res://rules/season.gd")
const Shop = preload("res://rules/shop.gd")
const Items = preload("res://rules/shop_items.gd")
const Perks = preload("res://rules/perks.gd")
const Teams = preload("res://rules/teams.gd")
const Dice = preload("res://rules/dice.gd")
const Any = preload("res://tests/any_choice.gd")
const P = Match.Phase

var checks := 0
var wrong := 0


func same(got, wanted, about: String) -> void:
	checks += 1
	if got != wanted:
		wrong += 1
		if wrong < 20:
			print("WRONG %s: %s, not %s" % [about, str(got).left(300), str(wanted).left(300)])


func _initialize() -> void:
	one_place()
	draws_it()
	small_decks()
	two_copies()
	always_a_play()
	stays_used()
	in_the_shop()
	on_offer()
	the_rival()
	deck_is_secret()
	print("SPECIAL CARDS %d checks, wrong: %d" % [checks, wrong])
	quit(1 if wrong else 0)


class Fixed:
	var chance: float
	func _init(roll_: float) -> void: chance = roll_
	func roll() -> float: return chance
	func between(a: int, _b: int) -> int: return a
	func gauss(middle: float, _spread: float) -> float: return middle


## "plays" plays, ids from 1, then "challenges" Challenges, ids from 51.
func team(plays: int, challenges: int, heads := []) -> Dictionary:
	var made := Teams.whole(Teams.balanced())
	made.cards = range(plays).map(func(i): return {id = i + 1, family = i % 4, effect = "", upgrades = []})
	for i in challenges:
		made.cards.append(Teams.special("CHALLENGE", 51 + i))
	made.heads = heads
	return made


## Your drive has just started. The piles can be said as ids: [hand, draw (the next card last), discard].
func drive(yours: Dictionary, piles := [], number := 1) -> RefCounted:
	var made := Match.new(yours, Teams.rival(number), number)
	made.start_with(Match.YOU)
	made._new_drive(Match.YOU, 40)
	if piles:
		put(made, piles)
	return made


func put(made, piles: Array) -> void:
	var all: Array = made._teams[0].team.cards
	for i in 3:
		made._teams[0].set(["hand", "draw", "discard"][i], piles[i].map(func(id): return all.filter(func(card): return card.id == id)[0]))


func ids(made) -> Array:
	return ["hand", "draw", "discard"].map(func(pile): return made._teams[0].get(pile).map(func(card): return card.id))


func used(made) -> Array:
	return made.piles().discard.filter(func(card): return card.used).map(func(card): return card.id)


func one_place() -> void:
	same([Perks.is_play({effect = ""}), Perks.is_play({effect = "SWITCH"}), Perks.is_play({effect = "CHALLENGE"})], [true, true, false], "what is a play")
	for name in Perks.TABLE[Perks.SPECIAL]:
		same([Perks.TABLE[Perks.CARD].has(name), Items.TABLE["NEW CARD"].has(name), Perks.line(Perks.SPECIAL, name) != ""], [false, true, true], name + " is one or the other, sold, and has a line")
	var yours := team(4, 2)
	yours.cards[0].effect = "COPIES"
	yours.cards[1].family = 0
	var made := Match.new(yours, Teams.rival(1), 1)
	same(made._teams[0].copies, [2, 0, 1, 1], "COPIES counts plays only")


## The play being undone is the one that drew the Challenge: it is in the deck again, and leaves it from there.
func draws_it() -> void:
	var made := drive(team(6, 1), [[1, 2, 3], [4, 5, 51], [6]])
	same([made.can_challenge(), made.hand().size()], [false, 3], "before")
	made.play(1)
	same([ids(made), made.can_challenge(), made.hand()[0].can], [[[51, 2, 3], [4, 5], [6, 1]], true, true], "the play draws it")
	same(made.hand()[0].keys().map(func(one): return str(one)), ["id", "family", "effect", "can", "undoes"], "what a hand says of it")
	made.play(51)
	same([ids(made), used(made)], [[[1, 2, 3], [4, 5], [6, 51]], [51]], "the play is back in its place, and the Challenge is used")
	# the play that shuffled the discard pile back in
	made = drive(team(4, 1), [[1, 2, 51], [], [3, 4]])
	made.play(1)
	same([ids(made)[0].size(), ids(made)[1].size(), ids(made)[2]], [3, 2, []], "shuffled in")
	made.play(51)
	same([ids(made)[0].slice(0, 2), ids(made)[0][2] in [3, 4], ids(made)[1].size(), ids(made)[2]], [[1, 2], true, 1, [51]], "undone, and shuffled again for the Challenge's spot")
	# after the drive has ended, it is in your hand still
	made = drive(team(6, 1), [[1, 2, 3], [4, 5, 51], [6]])
	made._dice = Fixed.new(0.0)
	made.play(1)
	same([made.phase, made.hand(), made.can_challenge(), made.ready_specials()[0].undoes], [P.SCHEME, [], true, {kind = "play", family = 0, result = "turnover", yards = 0, end = "fumble"}], "drawn by the play that lost the ball")
	made.play(51)
	same([made.phase, ids(made)], [P.OFFENSE, [[1, 2, 3], [4, 5], [6, 51]]], "and the ball is yours again")


## The smallest deck, with every number of Challenges, also with Big Hand: played any way at all, all is as it should be.
func small_decks() -> void:
	for challenges in 4:
		for heads in [[], ["BIG HAND"]]:
			var size: int = 3 + heads.size()
			for number in 40:
				var dice := Dice.new("small", number)
				var made := Match.new(team(4 - challenges, challenges, heads), Teams.rival(number), number)
				while made.phase != P.OVER:
					var gone := used(made)
					if made.phase == P.OFFENSE:
						var now := ids(made)
						var all: Array = now[0] + now[1] + now[2]
						all.sort()
						same([all, now[0].size(), made.plays().size() > 0], [range(1, 5 - challenges) + range(51, 51 + challenges), mini(size, 4 - gone.size()), true], "4 cards, %d Challenges, a hand of %d, %d used" % [challenges, size, gone.size()])
						same([made.piles().deck, gone], [now[1].size(), now[2].filter(func(id): return id > 50)], "only used ones are in the discard pile")
					Any.choose(made, dice)


func two_copies() -> void:
	var made := drive(team(6, 2), [[1, 51, 52], [3, 4, 5], []])
	same(made.ready_specials(), [], "nothing to undo yet")
	for id in [51, 52]:
		same([made.may("play", [51]), made.may("play", [52])], [false, false], "neither can be played")
		made.play(made.plays()[0].id)
		same(made.ready_specials().map(func(card): return card.id), [51, 52].filter(func(one): return one >= id), "all that are left can")
		var event: Dictionary = made.play(id)[0]
		same([event.kind, used(made), id in ids(made)[0]], ["challenge", range(51, id + 1), false], "each works once")
	made.play(made.plays()[0].id)
	same([made.can_challenge(), made._undo], [false, {}], "and no more")
	# the second of two in the hand can go first
	made = drive(team(6, 2), [[1, 51, 52], [3, 4, 5], []])
	made.play(1)
	made.play(52)
	same(ids(made), [[1, 51, 5], [3, 4], [52]], "its own spot is filled")


func always_a_play() -> void:
	var made := drive(team(3, 3), [[1, 51, 52], [2, 3, 53], []])
	made.play(1)
	same(ids(made), [[3, 51, 52], [2, 53], [1]], "the next play comes instead of a third Challenge, which stays where it was")
	made = drive(team(2, 3), [[1, 51, 52], [53], [2]])
	made.play(1)
	same([ids(made)[0][0] in [1, 2], ids(made)[0].slice(1), ids(made)[1].size(), ids(made)[2]], [true, [51, 52], 2, []], "with no play left in the deck, the discard pile is shuffled in first")
	made = drive(team(1, 3), [[1, 51, 52], [53], []])
	made.play(1)
	same([ids(made)[0], ids(made)[1], made.can_challenge()], [[1, 51, 52], [53], true], "even the one just played")
	made.play(51)
	same(ids(made), [[1, 53, 52], [], [51]], "another card takes the Challenge's spot")
	made.play(1)
	made.play(53)
	same(ids(made), [[1, 52], [], [51, 53]], "with nothing left to draw, you hold fewer")
	for number in 200:
		made = drive(team(1, 9), [], number)
		same([made.hand().size(), made.plays().size()], [3, 1], "the play comes last if it must")


## Through a whole match: new drives, halftime, and overtime.
func stays_used() -> void:
	var seen := {}
	for number in 400:
		var dice := Dice.new("long", number)
		var made := Match.new(team(6, 2), Teams.rival(number), number)
		var gone := []
		while made.phase != P.OVER:
			if gone:
				seen["overtime" if made.half == 3 else "halftime" if made.half == 2 else "first half"] = true
			same([used(made), made.hand().any(func(card): return card.id in gone)], [gone, false], "used ones stay in the discard pile, in the order they went")
			if made.phase == P.OFFENSE and made.half < 3 and made.clock > 30:
				made.score = [0, 0]
			var next := Any.pick(made, dice)
			made.callv(next[0], next[1])
			if next[0] == "play" and next[1][0] > 50:
				gone.append(next[1][0])
		var again := Match.new(team(6, 2), Teams.rival(number), number + 1)
		same([again.piles(), again._teams[0].uses], [{deck = 8, discard = []}, {}], "back in the deck for the next match")
	same(seen.size(), 3, "both halves and overtime: %s" % [seen.keys()])


func offer(kind: String, name := "", family := -1) -> Dictionary:
	return {kind = kind, name = name, side = "", family = family, bought = false}


func in_the_shop() -> void:
	var run: Season = Season.begin("OWLS", "2340c4", "STANDARD", 5)
	run.decide("pick_heads", [run.heads[0][0], run.heads[1][0]])
	for i in 8:
		run.decide("draft", [0])
	var shop := run.shop
	shop.ap = 50
	shop.week = 5
	var buy := func(what: Dictionary, card := -1): shop.offers.PLAYBOOK[0] = what; return run.decide("buy", ["PLAYBOOK", 0, card]).why
	for i in 3:
		same([buy.call(offer("NEW CARD", "CHALLENGE")), run.team.cards[-1], shop.ap], ["", {id = 9 + i, family = -1, effect = "CHALLENGE", upgrades = []}, 48 - 2 * i], "bought for 2 AP, again and again")
		shop.offers.PLAYBOOK = []
		same(shop._choices("PLAYBOOK", "NEW CARD").filter(func(one): return one.name == "CHALLENGE"), [offer("NEW CARD", "CHALLENGE")], "and offered again")
		shop._fill()
	shop.offers.PLAYBOOK[0] = offer("NEW CARD", "CHALLENGE")
	var shown: Dictionary = run.shop_view().sections.PLAYBOOK.offers[0]
	same([shown.title, shown.when, shown.line, shown.rarity, shown.price, shown.special], ["CHALLENGE", "ONCE A GAME", "UNDO YOUR LAST PLAY OR MISSED FIELD GOAL", "RARE", 2, true], "its words")
	same("PLAY" in Shop.line("NEW CARD", "CHALLENGE").replace("YOUR LAST PLAY", ""), false, "it is never called one")
	# upgrades and removing
	same(buy.call(offer("CARD UPGRADE"), 9), "ONLY A PLAY CAN HAVE IT", "no upgrade for it")
	var book := shop.playbook("CARD UPGRADE")
	same([book.count, book.specials.size(), book.specials[0].count, book.specials[0].ids, book.specials[0].why], [11, 1, 3, [9, 10, 11], "ONLY A PLAY CAN HAVE IT"], "equal ones stand together in the PLAYBOOK")
	same([book.plays.all(func(play): return play.cards.all(func(one): return one.effect != "CHALLENGE")), "left" in str(book)], [true, false], "apart from the plays, and nothing says what is left")
	for card in run.team.cards.slice(0, 8):
		card.upgrades = ["WINDOW"]
	same(shop._choices("PLAYBOOK", "CARD UPGRADE"), [], "no play left to upgrade")
	same([buy.call(offer("REMOVE ONE CARD"), 9), run.team.cards.size()], ["", 10], "it can be removed")
	run.team.cards.assign([run.team.cards[0], run.team.cards[8], run.team.cards[9], Teams.special("CHALLENGE", 20), Teams.special("CHALLENGE", 21)])
	shop.open(6, false)
	same(shop.playbook("REMOVE ONE CARD").plays[0].cards[0].why, "A DECK NEEDS 1 PLAY", "the screen says so")
	same([buy.call(offer("REMOVE ONE CARD"), 1), run.team.cards.size()], ["A DECK NEEDS 1 PLAY", 5], "but never the last play")
	same([buy.call(offer("REMOVE ONE CARD"), 20), run.team.cards.size()], ["", 4], "down to 4 cards, 3 of them Challenges")
	shop.open(7, false)
	same([buy.call(offer("REMOVE ONE CARD"), 21), shop._choices("PLAYBOOK", "REMOVE ONE CARD")], ["A DECK NEEDS 4 CARDS", []], "and no fewer")


## As often as SWITCH, COPIES, or FRESH LEGS, counting the one for each play.
func on_offer() -> void:
	var run: Season = Season.begin("OWLS", "2340c4", "STANDARD", 5)
	for week in [1, 4, 5, 7, 10]:
		var shop := Shop.new(run.team, 9)
		shop.week = week
		var all: Array = shop._choices("PLAYBOOK", "NEW CARD")
		var weights: Array = shop._weights(all)
		var by := {}
		for i in all.size():
			by[all[i].name] = by.get(all[i].name, 0.0) + weights[i]
		if week < 5:
			same(by.has("CHALLENGE"), false, "not before week 5")
		else:
			same(["SWITCH", "COPIES", "FRESH LEGS", "CHALLENGE"].map(func(name): return roundi(by[name] * 100)), [25, 25, 25, 25], "a quarter of the Rare cards each")
	var drawn := {}
	var shop := Shop.new(run.team, 9)
	shop.week = 6
	for i in 9000:
		shop.offers.PLAYBOOK = []
		shop._draw("PLAYBOOK")
		drawn[shop.offers.PLAYBOOK[0].name] = drawn.get(shop.offers.PLAYBOOK[0].name, 0) + 1
	same(absf(drawn.CHALLENGE - drawn.SWITCH) < 130, true, "as drawn: %s" % drawn)


func the_rival() -> void:
	for level in ["EASY", "STANDARD", "HARD"]:
		for number in 20:
			var run: Season = Season.begin("OWLS", "2340c4", level, number)
			for week in [1, 5, 10]:
				var made: Dictionary = Season.Rivals.build(run.teams[week - 1], Season.Rivals.row(level, week, 0), number)
				same(made.team.cards.all(Perks.is_play), true, "a rival never has one")


## Everything a screen is given is the same whatever lies in the deck, in any order: only how many cards are left shows. Whatever scheme the rival is in, only the numbers on
## the plays in hand differ (the user left that as it is, 2027-01-01).
func deck_is_secret() -> void:
	for phase in [P.OFFENSE, P.SCHEME]:
		var seen := {}  # by the scheme
		var rest := {}
		for deck in [[4, 5, 6, 51], [51, 6, 5, 4], [6, 4, 51, 5], [7, 8, 9, 10]]:
			for family in 4 if phase == P.OFFENSE else 1:  # once the drive is over there is no scheme of theirs to hide
				var made := drive(team(12, 2), [[1, 2, 52], deck, [3]])
				if phase == P.OFFENSE:
					made._schemes[1] = made._read_scheme(1, family, false)
				else:
					made.phase = phase
				seen[str([family, made.hand()])] = true
				rest[str([made.hand().map(func(one): return [one.id, one.get("can")]), made.piles(), made.ready_specials(), made.scene(), made.stats()])] = true
		same([seen.size(), rest.size()], [4 if phase == P.OFFENSE else 1, 1], "what a screen is given, whatever lies in the deck")
	var keys: Dictionary = drive(team(6, 1)).piles()
	same([keys.keys().map(func(key): return str(key)), typeof(keys.deck)], [["deck", "discard"], TYPE_INT], "the deck is only a number")
