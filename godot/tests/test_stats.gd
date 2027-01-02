extends SceneTree
## The numbers a screen shows are the match's own: each team's stats, counted a second way here from what happened, and every player's stats against
## the card or scheme he plays.   Godot --headless --path godot --script tests/test_stats.gd

const Match = preload("res://rules/match.gd")
const Rules = preload("res://rules/play_rules.gd")
const Teams = preload("res://rules/teams.gd")
const Season = preload("res://rules/season.gd")
const Perks = preload("res://rules/perks.gd")
const Collection = preload("res://screens/collection.gd")
const Dice = preload("res://rules/dice.gd")
const Any = preload("res://tests/any_choice.gd")
const AnySeason = preload("res://tests/any_season.gd")

var checks := 0
var wrong := 0


func same(got, wanted, about: String) -> void:
	checks += 1
	if got != wanted:
		wrong += 1
		if wrong < 9:
			print("WRONG %s: %s, not %s" % [about, str(got).left(300), str(wanted).left(300)])


func _initialize() -> void:
	matches()
	players()
	known_players()
	stamina()
	views()
	print("STATS %d checks, wrong: %d" % [checks, wrong])
	quit(1 if wrong else 0)


## Every match is counted again from its events alone. An undone play is taken off the list, as a person with a pencil would.
func matches() -> void:
	var undone := 0
	var tries := 0
	var sacks := 0
	for number in 250:
		var dice := Dice.new("stats", number)
		var team := Teams.random(dice)
		team.challenge = true
		var game := Match.new(team, Teams.rival(number), number)
		var seen := []
		while game.phase != Match.Phase.OVER:
			var choice := Any.pick(game, dice)
			var events = game.callv(choice[0], choice[1])
			if choice[0] == "challenge":
				if seen[-1].kind == "play":
					undone += 1
				seen.pop_back()
			else:
				seen += events if events is Array else []
			var wanted := [["TOTAL YARDS", 0, 0], ["RUSHING", 0, 0], ["PASSING", 0, 0], ["PLAYS", 0, 0], ["BIG PLAYS", 0, 0], ["TURNOVERS", 0, 0], ["LONGEST PLAY", 0, 0]]
			for one in seen:
				tries += int(one.kind == "two")
				if one.kind != "play":
					continue
				var side: int = one.side + 1
				sacks += int(one.result == "loss" and one.family > 1)
				wanted[0][side] += one.yards
				wanted[1 if one.family < 2 else 2][side] += one.yards
				wanted[3][side] += 1
				wanted[4][side] += int(one.result == "big_play")
				wanted[5][side] += int(one.end in ["fumble", "interception"])
				wanted[6][side] = maxi(wanted[6][side], one.yards)
				if one.result == "incompletion":
					same(one.yards, 0, "an incompletion gains nothing")
			same(game.stats(), wanted, "match %d's stats" % number)
			for i in [1, 2]:
				same(game.stats()[0][i], game.stats()[1][i] + game.stats()[2][i], "rushing plus passing")
	same(undone > 50 and tries > 50 and sacks > 50, true, "undone plays (%d), tries (%d), and sacks (%d) all came up" % [undone, tries, sacks])


## Any player on any team: his stats are what a rested play of his says against someone just as strong.
func players() -> void:
	for number in 200:
		var team := Teams.random(Dice.new("players", number))
		var shop := Season.Shop.new(team, number)
		for who in shop.players():
			var family: int = who.family
			var against := Teams.make([[""], [""], [""], [""]], [50, 50, 50, 50], [50, 50, 50, 50])
			var number_of := func(i): return int(who.stats[i][1])
			var game := Match.new(team, Teams.rival(number), 1)
			game._new_drive(int(who.side == "defense"), 40)
			game._teams[1] = Match.Team.new(against, Dice.new("deck", 1))
			against = game._teams[1].team
			game.score = [0, 0]
			for one in game._teams:
				one.plays = [family, [1, 0, 3, 2][family]]
			if who.side == "offense":
				against.defense[family] = who.now
				game._schemes = [{}, {}]
				game._teams[0].hand = [{id = 99, family = family, effect = ""}]
				var card: Dictionary = game.hand()[0]
				same([number_of.call(0), number_of.call(1), cost_of(who.stats[2])], [card.power, card.big_play, card.uses], "%s's card" % who.position)
			else:
				var scheme: Dictionary = game.schemes()[family]
				same([number_of.call(0), cost_of(who.stats[2], "defense")], [scheme.power, scheme.uses], "%s's scheme" % who.position)
				against.offense[family] = who.now
				same(number_of.call(1), game._read_card(Match.RIVAL, {id = 99, family = family, effect = ""}, false).turnover, "%s's turnovers" % who.position)


## The mistake that was in the pictures, and the words.
func known_players() -> void:
	var team := Teams.whole(Teams.balanced().duplicate(true)).merged({assistants = ["FOURTH-QUARTER CONDITIONING", "OPEN FIELD", "TWO-MINUTE DRILL"], offense_stamina = [50, 60, 40, 50], defense_stamina = [60, 50, 40, 70]}, true)
	var stats: Array = Season.Shop.new(team, 1).players().map(func(who): return who.stats.map(func(one): return one[1]))
	same(stats[2], ["58", "7%", "50"], "FOURTH-QUARTER CONDITIONING helps a QB who tires fast")
	same(stats[1], ["58", "22%", "70"], "OPEN FIELD and HOME RUN")
	same(stats[0], ["58", "10%", "MAX"], "IRON MAN")
	same([stats[4], stats[7]], [["50", "2%", "60"], ["50", "6%", "70"]], "a D-line and a BALL HAWK CB, whose stamina is said like the offense's")
	var run: Season = Season.begin("OWLS", "2340c4", "STANDARD", 1199)
	run.decide("pick_heads", [run.heads[0][0], run.heads[1][0]])
	while run.phase == Season.Phase.DRAFT:
		var view := run.draft_view()
		run.decide("draft", [1])
		same(run.team_view().players[view.number - 1].stats[0][1], view.choices[1].stats[0][1], "a drafted player is who he was on the draft screen")
	for section in ["TEAM"]:
		for slot in 4:
			var after := run.shop.player_after(section, slot)
			if after:
				run.shop.ap = 99
				run.decide("buy", [section, slot])
				same(run.team_view().players.filter(func(who): return who.position == after.position)[0], after, "what an offer promises is what you get")


## Stamina is a rating: what a line adds is what his number on every screen, and what a use costs him in a match, really do. Only "never loses stamina" is MAX.
func stamina() -> void:
	for side in ["offense", "defense"]:
		var kind: String = Perks.PLAYER if side == "offense" else Perks.DEFENDER
		var sizes: Array = Perks.TABLE[kind].keys().filter(func(name): return name.begins_with("STAMINA"))
		same(sizes.map(func(name): return Perks.line(kind, name)), ["+4 STAMINA", "+8 STAMINA", "+12 STAMINA", "+16 STAMINA"], "the upgrades for the " + side)
		for rating in [40, 50, 60, 70]:
			var plain := Teams.whole(Teams.balanced(false)).merged({side + "_stamina": [rating, rating, rating, rating]}, true)
			same([shown_stamina(plain, side), used(plain, side)], [str(rating), cost_of(["", str(rating)], side)], "a rating of %d" % rating)
			for one in sizes.map(func(name): return [kind, name]) + ([[Perks.ASSISTANT, "FOURTH-QUARTER CONDITIONING"], [Perks.PERK, "IRON MAN"]] if side == "offense" else [[Perks.ASSISTANT, "IRON LUNGS"]]):
				var team: Dictionary = plain.duplicate(true)
				match one[0]:
					Perks.ASSISTANT: team.assistants = [one[1]]
					Perks.PERK: team.offense_perks[2] = one[1]
					_: team[side + "_upgrades"][2] = [one[1]]
				var line: String = Perks.line(one[0], one[1])
				var never := "NEVER LOSES STAMINA" in line
				same([shown_stamina(team, side), used(team, side)], ["MAX", 0] if never else [str(rating + number_in(line)), cost_of(["", str(rating + number_in(line))], side)], "%s for a player with %d" % [one[1], rating])
			if side == "offense":
				for one in [[Perks.HEAD, "WEAR DOWN"], [Perks.PERK, "BRUISER"]]:  # what yours does to theirs
					same(used(plain, side, one), cost_of(["", str(rating + number_in(Perks.line(one[0], one[1])))]), "%s against a player with %d" % [one[1], rating])
	for number in 300:
		var team := Teams.random(Dice.new("stamina", number))
		var players: Array = Season.Shop.new(team, 1).players()
		for family in 4:
			var never: bool = Teams.items_on(team, "offense", family).any(func(one): return "NEVER LOSES STAMINA" in Perks.line(one[0], one[1]))
			same([players[family].stats[2][1] == "MAX", players[family + 4].stats[2][1] == "MAX"], [never, false], "MAX only for who never loses any")
	same(Perks.line(Perks.CARD, "FRESH LEGS"), "USES NO STAMINA. +8% BIG PLAY", "FRESH LEGS")
	var said := Season.Shop.Items.LINES.values()
	for kind in Perks.TABLE:
		for name in Perks.TABLE[kind]:
			said.append(Perks.line(kind, name))
			said += Perks.rows(kind, name).map(func(row): return Perks.gain({moves = row[2], by = row[3]}) if row[2] in ["stamina", "rival_stamina"] else "")
	var page := Collection.new()  # and in the Collection, of everything there is
	page.fit_to(Vector2(1280, 720), Rect2(12, 12, 1256, 696), false)
	var things := 0
	for tab in 4:
		page.tab = tab
		page.look()
		things += page.things.size()
		for thing in page.things:
			var about := Collection.about(thing.id[1], thing.id[2])
			same([about.line != "", about.rows.size() > 0], [true, true], "something to tell of %s" % [thing.id])
			said += [about.line, about.kind] + about.rows.map(func(row): return "%s %s" % [row[0], row[1]])
	page.free()
	same(things, 4 + 8 + 12 + 12 + 14 + 15 + 6, "everything is in the Collection")
	var bar := RegEx.create_from_string("\\bBARS?\\b")
	same(said.filter(func(line): return bar.search(line) != null), [], "no line talks about bars")
	var old := RegEx.create_from_string("USED AGAIN|HIS SCHEME|NOT FEWER|NEW SCHEME|SAME SCHEME|^NEW PLAY:|^REPEAT:")
	same(said.filter(func(line): return old.search(line) != null), [], "and none has the old words")


static func number_in(line: String) -> int:
	return int(RegEx.create_from_string("[+-]\\d+(?= STAMINA)").search(line).get_string())


## The stamina a shop or depth chart shows for this player.
static func shown_stamina(team: Dictionary, side := "offense", family := 2) -> String:
	return Season.Shop.new(team, 1).players()[family + 4 * int(side == "defense")].stats[2][1]


## What one play costs somebody with this stamina on a screen, in parts of 960: half of it at 40, an eighth at 70, and nothing at 100. A defender pays a quarter.
static func cost_of(stat: Array, side := "offense") -> int:
	if stat[1] == "MAX":
		return 0
	var rating := int(stat[1])
	return int(lerpf(480, 120, (rating - 40) / 30.0) if rating <= 70 else lerpf(120, 0, (rating - 70) / 30.0)) / (1 if side == "offense" else 4)


## What the QB really loses on a play, or the safety on a play of a drive he leads, against one of these: [kind, name] or [].
static func used(team: Dictionary, side: String, against := []) -> int:
	var other := Teams.whole(Teams.balanced(false))
	if against:
		if against[0] == Perks.HEAD:
			other.heads = [against[1]]
		else:
			other.defense_perks = [against[1], against[1], against[1], against[1]]
	var game := Match.new(team, Teams.rival(1), 1)
	if side == "defense":
		game._new_drive(1, 40)
		game._set_scheme(0, game.schemes()[2])
		game._run(1, game._rival_card())
		return 960 - game._teams[0].defense_left[2]
	game._new_drive(0, 40)
	game._teams[1] = Match.Team.new(other, Dice.new("deck", 1))
	game._schemes = [{}, Rules.read_scheme(1)]
	return game._read_card(Match.YOU, {id = 99, family = 2, effect = ""}, false).uses


## What the new screens read: the result, the news before a shop, the playbook, and what a match shows again after the game was closed.
func views() -> void:
	for number in 60:
		var run: Season = Season.begin("OWLS", "2340c4", "EASY", number)
		var dice := Dice.new("views", number)
		var weeks := 0
		while run.phase != Season.Phase.OVER:
			if run.phase == Season.Phase.SHOP and run.week < 10 and not run.shop.bye and dice.roll() < 0.1:
				run.shop.offers.TEAM[1] = {kind = "BYE WEEK", name = "", side = "", family = -1, bought = false}
				run.shop.ap = 9
				run.shop.bye_bought = false
				same(run.decide("buy", ["TEAM", 1]).why, "", "a Bye Week")
				run.decide("leave_shop")
				var bye := run.result_view()
				same([bye.result, bye.stats, bye.season.week, bye.next.week, run.news], ["BYE", [], run.week - 1, run.week, ["BYE"]], "a Bye Week's result")
				if dice.roll() < 0.5:
					same([run.decide("seen").why, run.news, run.result_view().next.week], ["", [], run.week], "it was read")
				continue
			if run.phase == Season.Phase.MATCH:
				if run.game.phase != Match.Phase.OVER:
					same(run.result_view(), {}, "no result before the end") if dice.roll() < 0.02 else null
					if dice.roll() < 0.2:
						playbook(run)
					var choice := Any.pick(run.game, dice)
					var done := run.decide(choice[0], choice[1])
					same([run.last.what, run.last.events], [choice[0], done.events], "what a screen would show again")
					if dice.roll() < 0.3:
						run.decide("seen", [true])
						same(run.last.read, 1, "part of it was read")
					if dice.roll() < 0.3:
						same([run.decide("seen").why, run.last, run.decide("seen").why], ["", {}, "NOT NOW"], "it was read")
					continue
				run.game.score = [20 + number % 3, 3] if dice.roll() < 0.9 or run.playoff_round else [3, 20]
				var before := JSON.stringify(run.to_save())
				var view := run.result_view()
				same(JSON.stringify(run.to_save()), before, "looking at the result changes nothing")
				var week := [run.week, run.playoff_round]
				same([view.season.week, view.season.playoff_round, view.score, view.stats], week + [run.game.score, run.game.stats()], "the match just played")
				run.decide("finish_match")
				same([view.season.record, view.season.history, view.result], [run.record(), run.history, run.history[-1].result], "with it counted")
				same([view.next.phase, view.next.week, view.next.playoff_round, view.next.ending], [run.phase, run.week, run.playoff_round, run.ending], "what comes next")
				same(run.news, ["BRACKET"] if run.playoff_round and run.phase == Season.Phase.SHOP else [], "the bracket before each round's shop")
				weeks += 1
				continue
			run.decide.callv(AnySeason.pick(run, dice))
		same(run.decide("seen").why, "NOT NOW", "nothing to read once it is over")


func playbook(run: Season) -> void:
	var view := run.playbook_view()
	var cards := []
	for play in view.plays:
		cards += play.cards
	same([view.count, cards.reduce(func(sum, one): return sum + one.count, 0)], [run.team.cards.size(), run.team.cards.size()], "every card once")
	if run.game.phase == Match.Phase.OFFENSE:
		same(cards.reduce(func(sum, one): return sum + one.left, 0), run.game._teams[0].draw.size(), "the cards left to draw")
		same(run.game.left_to_draw(), range(0, 99).filter(func(id): return run.game._teams[0].draw.any(func(card): return card.id == id)), "never in the order they will come")
	for one in run.shop.playbook(null, "CARD UPGRADE").plays[0].cards:
		same(one.why, "THAT CARD ALREADY HAS IT" if one.upgraded else "", "why not this card")
