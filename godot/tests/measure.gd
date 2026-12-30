extends SceneTree
## How much each item moves the good simulated player's wins, on a drafted team in the middle of a Standard run. Every team plays the same matches, so most of the luck cancels out.
##     Godot --headless --path godot --script tests/measure.gd -- group matches first_seed part parts
## "group" is one of GROUPS. (make/measure.sh runs the parts side by side and adds them up)

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
const Rivals = preload("res://rules/rivals.gd")
const Good = preload("res://tests/good_player.gd")

const GROUPS := {"coaches": [Perks.HEAD, Perks.ASSISTANT], "perks": [Perks.PERK], "plays": [Perks.CARD], "upgrades": [Perks.PLAYER, Perks.DEFENDER], "transfers": ["TRANSFER"], "trimming": ["TRIM"], "piles": ["PILE"]}
const WEEK := 3  # whose Standard rival they meet
const HAS := [["POWER 2", "BIG PLAY 2"], ["POWER 2", "TURNOVER"]]  # what every player on offense, and on defense, has already
const PLAN := [["HEAD", "SAME DEFENSE"], ["PERK", "STUBBORN"], ["ASSISTANT", "IRON LUNGS"]]  # worth little alone: also measured with two upgrades on one scheme
const ONE_PLAY := [["HEAD", "SAME PLAY"], ["PERK", "BROKEN RECORD"], ["CARD", "REPEAT"], ["PERK", "IRON MAN"]]  # ... and with a deck of mostly one play


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if not GROUPS.has(args[0]):
		print("WRONG: measure one of ", ", ".join(GROUPS.keys()))
		return quit(1)
	var teams := [["", "NOTHING"]]
	for kind in GROUPS[args[0]]:
		match kind:
			"PILE":  # many of one kind, on all four players: what a late team is made of
				for name in ["POWER 4", "BIG PLAY 4", "D POWER 4", "TURNOVER 3"]:
					teams += [[kind, "1 " + name], [kind, "3 " + name]]
			"TRANSFER": teams += [[kind, "FOR AN OFFENSE PLAYER"], [kind, "FOR A DEFENDER"]]
			"TRIM": teams += range(1, 5).map(func(i): return [kind, "%d CARDS OUT" % i])
			_:
				for name in Perks.TABLE[kind]:
					teams.append([kind, name])
					if kind == Perks.CARD:
						teams.append(["ADDED", name])
					if [kind, name] in PLAN + ONE_PLAY:
						teams += [["PLAN", "THE PLAN FOR " + name], [kind, name + " WITH A PLAN"]]
	if args[0] == "plays":
		teams.append(["ADDED", ""])
	print("TEAMS|", JSON.stringify(teams))
	for number in range(int(args[2]) + int(args[3]), int(args[2]) + int(args[1]), int(args[4])):
		print("BY|", JSON.stringify(teams.map(func(one): return _play(one[0], one[1], number))))
	quit()


func _play(kind: String, name: String, number: int) -> int:
	var planned := name.trim_prefix("THE PLAN FOR ").trim_suffix(" WITH A PLAN")
	var family := number % 4  # an item for one player, or one play, is each one's in turn
	var even := [50, 50, 50, 50]
	var team := Teams.whole(Teams.make([["", ""], ["", ""], ["", ""], ["", ""]], even, even))
	var dice := Teams.Dice.new("drafted", number)
	if ONE_PLAY.any(func(one): return one[1] == planned) and planned != name:
		team = Teams.whole(Teams.make(Rules.FAMILIES.map(func(f): return ["", "", "", "", ""] if f == family else [""] if f == Rules.OPPOSITES[family] else []), even, even))
	team = team.duplicate(true)
	for f in 4:
		for side in ["offense", "defense"]:
			var stats := dice.shuffled(["power", "stamina", "chance"])
			Teams.sign(team, side, f, Teams.player("", side == "defense", [stats[0]], [stats[1]]))
		team.offense_upgrades[f] = HAS[0].duplicate()
		team.defense_upgrades[f] = HAS[1].duplicate()
	if planned != name and PLAN.any(func(one): return one[1] == planned):
		team.defense_upgrades[family] += ["SCHEME", "SCHEME"]
	match kind:
		Perks.HEAD: team.heads = [planned]
		Perks.ASSISTANT: team.assistants = [planned]
		Perks.PERK: (team.defense_perks if Perks.for_defense(Perks.PERK, planned) else team.offense_perks)[family] = planned
		Perks.PLAYER, Perks.DEFENDER:  # one is worth too little to see: all four players get one, and the table shows a quarter
			for f in 4:
				(team.offense_upgrades if kind == Perks.PLAYER else team.defense_upgrades)[f].append(planned)
		"PILE":
			var what := name.substr(2)
			for f in 4:
				for i in name.left(1).to_int():
					(team.defense_upgrades if what[0] in ["D", "T"] else team.offense_upgrades)[f].append(what.trim_prefix("D "))
		Perks.CARD: team.cards.filter(func(card): return card.family == family)[0].effect = planned
		"ADDED": team.cards.append({id = 90, family = family, effect = name, upgrades = []})
		"TRIM": team.cards = team.cards.slice(0, 8).filter(func(card): return card.id % 2 or card.id > 2 * name.to_int())  # one of each play at the end
		"TRANSFER":  # the old player's upgrades go with him
			var side := "defense" if name == "FOR A DEFENDER" else "offense"
			team[side + "_upgrades"][family] = []
			Teams.sign(team, side, family, Teams.transfer("", side == "defense", dice.shuffled(["power", "stamina", "chance"]).slice(0, 2)))
	var rival := Rivals.build(Rivals.draw(1, "OWLS", "2340c4", number)[0], Rivals.row("STANDARD", WEEK, 0), number)
	var made := Match.new(team, rival, number)
	while made.phase != Match.Phase.OVER:
		var choice := Good.choose(made)
		made.callv(choice[0], choice[1])
	return made.score[0] - made.score[1]
