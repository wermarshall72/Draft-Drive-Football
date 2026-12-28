extends SceneTree
## How much each head coach, assistant, and perk moves a careful player's wins. Every team plays the same matches, so
## most of the luck cancels out.   Godot --headless --path godot --script tests/measure.gd -- matches first_seed part parts
## With "stamina" last, it measures the three stamina levels and every item that changes stamina instead.
## (make/measure.sh runs the parts side by side and adds them up)

const Rules = preload("res://rules/play_rules.gd")
const Perks = preload("res://rules/perks.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
const Ai = preload("res://rules/rival_ai.gd")


static func reach(made, card: Dictionary) -> float:  # the chance of a first down
	var yards := range(card.low, card.high + 1).filter(func(y): return y >= made.to_go).size()
	return yards * (100 - card.turnover - card.miss - card.loss) / 100.0 / (card.high - card.low + 1)


func _worth(made, card: Dictionary) -> float:
	var chance := reach(made, card)
	var value: float = Ai.expected_gain(card) + (3 + made.down) * chance
	if made.down >= 3:
		value -= 1.5 * (1 - chance) * maxf(0, made.to_go - Ai.average(card)) / (5 - made.down)
	return value


func _play(made) -> int:
	var choices := 0
	while made.phase != Match.Phase.OVER:
		choices += 1
		match made.phase:
			Match.Phase.TOSS: made.call_toss(true)
			Match.Phase.CHOICE: made.choose_ball(true)
			Match.Phase.KICK: made.kick()
			Match.Phase.TRY: made.kick_try()
			Match.Phase.SCHEME:
				# the scheme that saves the most, from their label and every play they have shown so far
				var often := Rules.FAMILIES.map(func(f): return (4.0 if Rules.is_run(f) == made.rival.run_heavy else 1.0) + made._rival_plays.count(f))
				var saves: Array = made.schemes().map(func(s): return s.stops * often[s.family] - Rules.SCHEME_GIVE * often[Rules.OPPOSITES[s.family]])
				made.choose_scheme(saves.find(saves.max()))
			_:
				var lead: int = made.score[0] - made.score[1]
				var kick := "field_goal" if Ai.last_chance_kick(made.spot, made.clock, made.half, lead) else Ai.fourth_down(made.spot, made.to_go, made.clock, made.half, lead) if made.down == 4 else "go"
				var hand: Array = made.hand()
				if made.down == 4 and kick != "go" and lead > -20:  # they see their cards, so a good enough one is worth a try
					var best: float = hand.map(func(card): return reach(made, card)).max()
					if best >= (0.75 if kick == "field_goal" else 0.6 if made.spot >= 45 else 0.8):
						kick = "go"
				if kick == "field_goal" and made.can_field_goal():
					made.kick_field_goal()
				elif kick == "punt":
					made.punt()
				else:
					var worth := hand.map(func(card): return _worth(made, card))
					made.play(hand[worth.find(worth.max())].id)
	return choices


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
			_play(made)
			won += "1" if made.score[0] > made.score[1] else "0"
		print("WON|%s|%s|%s" % [teams[i][0], teams[i][1], won])
	quit()
