extends RefCounted
## One decision in a run, any at all, legal or not: [name, what with]. The random seasons and the save checks play with it.

const Season = preload("res://rules/season.gd")
const AnyChoice = preload("res://tests/any_choice.gd")


static func pick(run, dice) -> Array:
	var one_of := func(options: Array): return options[dice.between(0, options.size() - 1)]
	match run.phase:
		Season.Phase.HEADS: return ["pick_heads", [one_of.call(run.heads[0]), one_of.call(run.heads[1])]]
		Season.Phase.DRAFT: return ["draft", [dice.between(0, 2)]]
		Season.Phase.SHOP:
			var roll: float = dice.roll()
			var section: String = one_of.call(["TEAM", "PLAYBOOK"])
			if roll < 0.7:
				var card: int = one_of.call(run.team.cards).id if dice.roll() < 0.9 else -1
				return ["buy", [section, dice.between(0, 5), card]]
			if roll < 0.78: return ["next_day", []]
			if roll < 0.82: return ["unlock_slot", [section]]
			if roll < 0.86: return ["sell", [one_of.call(run.team.assistants) if run.team.assistants else "NOBODY"]]
			return ["leave_shop", []]
		Season.Phase.MATCH: return AnyChoice.pick(run.game, dice)
	return []
