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

const GROUPS := {"coaches": [Perks.HEAD, Perks.ASSISTANT], "perks": [Perks.PERK], "plays": [Perks.CARD], "upgrades": [Perks.PLAYER, Perks.DEFENDER], "transfers": ["TRANSFER"], "trimming": ["TRIM"], "piles": ["PILE"], "together": ["TOGETHER"], "stats": ["STAT"], "shares": ["SHARE"], "challenge": ["CHALLENGE"]}
const WEEK := 3  # whose Standard rival they meet
const HAS := [["POWER 2", "BIG PLAY 2"], ["POWER 2", "TURNOVER"]]  # what every player on offense, and on defense, has already
const PLAN := [["HEAD", "SAME DEFENSE"], ["PERK", "STUBBORN"], ["ASSISTANT", "IRON LUNGS"]]  # worth little alone: also measured with stamina and a stronger scheme for one defender
const ONE_PLAY := [["HEAD", "SAME PLAY"], ["PERK", "BROKEN RECORD"], ["CARD", "REPEAT"], ["PERK", "IRON MAN"]]  # ... and with a deck of mostly one play

## What a stat is worth: all four players of a side with it, on a team and against a rival with 55 in everything.
const STATS := ["OFFENSE POWER 40", "OFFENSE POWER 70", "OFFENSE STAMINA 40", "OFFENSE STAMINA 70", "OFFENSE +10% BIG PLAY", "DEFENSE POWER 40", "DEFENSE POWER 70", "DEFENSE STAMINA 40", "DEFENSE STAMINA 70", "DEFENSE +5% TURNOVER"]
## Twelve upgrades on one side, shared out: each player the same, or all in one or two of them, as they are, or with a deck of their plays.
const SHARES := ["EVENLY", "TO ONE", "TO TWO", "TO ONE, WITH HIS DECK", "TO TWO, WITH THEIR DECK", "TO ONE, STAMINA FIRST", "TO ONE, STAMINA FIRST, WITH HIS DECK", "TO TWO, STAMINA FIRST", "TO TWO, STAMINA FIRST, WITH THEIR DECK"]


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if not GROUPS.has(args[0]):
		print("WRONG: measure one of ", ", ".join(GROUPS.keys()))
		return quit(1)
	_group = args[0]
	var teams := [["", "NOTHING"]]
	for kind in GROUPS[args[0]]:
		match kind:
			"PILE":  # many of one kind, on all four players: what a late team is made of
				for name in ["POWER 4", "BIG PLAY 4", "STAMINA 4", "D POWER 4", "D STAMINA 4", "TURNOVER 3"]:
					teams += [[kind, "1 " + name], [kind, "3 " + name]]
			"TOGETHER": teams += [[Perks.HEAD, "WEAR DOWN"], [Perks.PERK, "BRUISER"], [kind, "WEAR DOWN + BRUISER"]]
			"TRANSFER": teams += [[kind, "FOR AN OFFENSE PLAYER"], [kind, "FOR A DEFENDER"]]
			"STAT": teams += STATS.map(func(name): return [kind, name])
			"SHARE":
				for side in ["OFFENSE", "DEFENSE"]:
					teams += SHARES.filter(func(name): return side == "OFFENSE" or "DECK" not in name).map(func(name): return [kind, side + " " + name])
			"CHALLENGE": teams += range(1, 4).map(func(i): return [kind, "%d IN THE DECK" % i])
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
	print("DRIVES|", JSON.stringify(_drives))
	print("POINTS|", JSON.stringify(_points))
	print("CHANCES|", JSON.stringify(_chances))
	quit()


var _group := ""
var _drives := []  # of the first team: [plays, its leader's stamina before and after, all there is]
var _points := []
var _chances := {}  # for each number of Challenges: plays that could be undone and how many with one in hand, the same for those that lost the ball, and how many were used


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
		team.defense_upgrades[family] += ["SCHEME", "STAMINA 3"]
	var rival := Rivals.build(Rivals.draw(1, "OWLS", "2340c4", number)[0], Rivals.row("STANDARD", WEEK, 0), number)
	if _group == "stats":
		for one in [team, rival.team]:
			for what in ["offense", "defense", "offense_stamina", "defense_stamina", "big_play", "takeaways", "offense_upgrades", "defense_upgrades"]:
				one[what] = [[], [], [], []] if what.ends_with("upgrades") else [55, 55, 55, 55] if what not in ["big_play", "takeaways"] else [0, 0, 0, 0]
	match kind:
		"STAT":
			var side := "offense" if name.begins_with("OFFENSE") else "defense"
			var by := int(name.right(2))
			var what := side if "POWER" in name else side + "_stamina" if "STAMINA" in name else "big_play" if "BIG PLAY" in name else "takeaways"
			if "%" in name:
				by = 10 if "BIG PLAY" in name else 5
			team[what] = [by, by, by, by]
		"CHALLENGE":
			for i in name.to_int():
				team.cards.append(Teams.special("CHALLENGE", 91 + i))
		"SHARE": _share(team, name, family)
		"TOGETHER":
			team.heads = ["WEAR DOWN"]
			team.defense_perks[family] = "BRUISER"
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
	var made := Match.new(team, rival, number)
	while made.phase != Match.Phase.OVER:
		if kind == "CHALLENGE" and not made._undo.is_empty():
			var at: Array = _chances.get_or_add(name, [0, 0, 0, 0, 0])
			var lost: bool = made.phase == Match.Phase.SCHEME
			at[2 if lost else 0] += 1
			at[3 if lost else 1] += int(made.can_challenge())
		var choice := Good.choose(made)
		if kind == "CHALLENGE" and choice[0] == "play" and made.can_challenge() and choice[1] == [made.ready_specials()[0].id]:
			_chances[name][4] += 1
		var events = made.callv(choice[0], choice[1])
		if choice[0] == "choose_scheme" and name == "NOTHING":
			var led: Array = events.filter(func(event): return event.has("your_leader"))
			if led:
				_drives.append([led.size(), led[0].your_leader[0].stamina, led[-1].your_leader[1].stamina, Rules.FULL])
	if name == "NOTHING":
		_points.append(made.score)
	return made.score[0] - made.score[1]


static func _share(team: Dictionary, name: String, family: int) -> void:
	var side := "offense" if name.begins_with("OFFENSE") else "defense"
	var other := (family + 2) % 4  # a run and a pass
	var get_some := [family] if "TO ONE" in name else [family, other] if "TO TWO" in name else Rules.FAMILIES
	team[side + "_upgrades"] = [[], [], [], []]
	var kinds := ["POWER 2", "STAMINA 2", "BIG PLAY 2" if side == "offense" else "TURNOVER"]
	for i in 12:
		var what: String = kinds[i / 4]
		if "STAMINA FIRST" in name:
			what = "STAMINA 2" if i < 6 * get_some.size() else "POWER 2"
		team[side + "_upgrades"][get_some[i % get_some.size()]].append(what)
	if "DECK" in name:
		var now: Array = Teams.make(Rules.FAMILIES.map(func(f): return Array(range(8 / get_some.size())).map(func(_i): return "") if f in get_some else []), [], []).cards
		team.cards = now.map(func(card): return card.merged({upgrades = []}))
