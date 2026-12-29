extends SceneTree
## How much each head coach, assistant, and perk moves a careful player's wins. Every team plays the same matches, so
## most of the luck cancels out.   Godot --headless --path godot --script tests/measure.gd -- matches first_seed part parts
## With "stamina" last, it measures the three stamina levels and every item that changes stamina instead.
## (make/measure.sh runs the parts side by side and adds them up)

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
const Careful = preload("res://tests/careful.gd")


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var count := int(args[0])
	var first := int(args[1])
	var teams := [["", "NOTHING"]]
	if args.size() > 4 and args[4] == "stamina":
		for level in ["GOOD", "BAD"]:
			for who in ["OFFENSE", "DEFENSE"]:
				teams.append(["LEVEL", "%s %s" % [level, who]])
				teams.append(["LEVEL", "%s ONE %s" % [level, who]])
		teams += [[Perks.PLAYER, "STAMINA"], [Perks.DEFENDER, "STAMINA"], [Perks.CARD, "FRESH LEGS"], [Perks.ASSISTANT, "FOURTH-QUARTER CONDITIONING"], [Perks.ASSISTANT, "IRON LUNGS"],
			[Perks.HEAD, "SAME DEFENSE"], [Perks.HEAD, "WEAR DOWN"], [Perks.PERK, "IRON MAN"], [Perks.PERK, "BRUISER"], [Perks.PERK, "STUBBORN"]]
	else:
		for kind in [Perks.HEAD, Perks.ASSISTANT, Perks.PERK]:
			for name in Perks.TABLE[kind]:
				teams.append([kind, name])
	for i in teams.size():
		if i % int(args[3]) != int(args[2]):
			continue
		var won := ""
		for number in range(first, first + count):
			var team := Teams.whole(Teams.balanced(false).duplicate(true))
			match teams[i][0]:
				Perks.HEAD: team.heads = [teams[i][1]]
				Perks.ASSISTANT: team.assistants = [teams[i][1]]
				Perks.PERK:  # one player has it, each in turn
					(team.defense_perks if Perks.for_defense(Perks.PERK, teams[i][1]) else team.offense_perks)[number % 4] = teams[i][1]
				Perks.PLAYER: team.offense_upgrades[number % 4] = [teams[i][1]]
				Perks.DEFENDER: team.defense_upgrades[number % 4] = [teams[i][1]]
				Perks.CARD: team.cards[[0, 3, 5, 8][number % 4]].effect = teams[i][1]  # on a plain card of each play in turn
				"LEVEL":  # all four players, or each in turn
					var words: PackedStringArray = teams[i][1].split(" ")
					for family in 4:
						if words.size() == 2 or family == number % 4:
							team[words[-1].to_lower() + "_stamina"][family] = words[0]
			var made := Match.new(team, Teams.rival(number), number)
			while made.phase != Match.Phase.OVER:
				var choice := Careful.choose(made)
				made.callv(choice[0], choice[1])
			won += "1" if made.score[0] > made.score[1] else "0"
		print("WON|%s|%s|%s" % [teams[i][0], teams[i][1], won])
	quit()
