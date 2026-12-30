extends SceneTree
## The numbers a screen shows are the match's own: each team's stats, counted a second way here from what happened, and every player's stats against
## the card or scheme he plays.   Godot --headless --path godot --script tests/test_stats.gd

const Match = preload("res://rules/match.gd")
const Rules = preload("res://rules/play_rules.gd")
const Teams = preload("res://rules/teams.gd")
const Season = preload("res://rules/season.gd")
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
				same([number_of.call(0), number_of.call(1), who.stats[2][3]], [card.power, card.big_play, -card.uses], "%s's card" % who.position)
			else:
				var scheme: Dictionary = game.schemes()[family]
				same([number_of.call(0), who.stats[2][3]], [scheme.power, -scheme.again], "%s's scheme" % who.position)
				against.offense[family] = who.now
				same(number_of.call(1), game._read_card(Match.RIVAL, {id = 99, family = family, effect = ""}, false).turnover, "%s's turnovers" % who.position)


## The mistake that was in the pictures, and the words.
func known_players() -> void:
	var team := Teams.whole(Teams.balanced().duplicate(true)).merged({assistants = ["FOURTH-QUARTER CONDITIONING", "OPEN FIELD", "TWO-MINUTE DRILL"], offense_stamina = ["NORMAL", "GOOD", "BAD", "NORMAL"]}, true)
	var stats: Array = Season.Shop.new(team, 1).players().map(func(who): return who.stats.map(func(one): return one[1]))
	same(stats[2], ["58", "7%", "-1.5 BARS"], "FOURTH-QUARTER CONDITIONING saves a BAD QB half a bar")
	same(stats[1], ["58", "22%", "-0.5 BAR"], "OPEN FIELD and HOME RUN")
	same(stats[0], ["58", "10%", "0 BARS"], "IRON MAN")
	same(stats[4], ["50", "2%", "-2 YARDS"], "an average D-line")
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
