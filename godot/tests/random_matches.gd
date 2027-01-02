extends SceneTree
## Any choice at all, with any items at all, thousands of times: every match ends, and every number stays sensible.
##     Godot --headless --path godot --script tests/random_matches.gd [-- matches first_seed]

const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
const Dice = preload("res://rules/dice.gd")
const Perks = preload("res://rules/perks.gd")
const Rules = preload("res://rules/play_rules.gd")
const Any = preload("res://tests/any_choice.gd")
const P = Match.Phase

var wrong := 0


func bad(what: String) -> void:
	wrong += 1
	if wrong < 6:
		print("WRONG ", what)


## Every card is in one pile, a used Challenge in the discard pile, and a hand is as large as it can be, with a play in it.
func _cards(made, deck: Array, size: int, used: int, number: int) -> void:
	var yours = made._teams[0]
	if not yours.hand:
		return
	var all: Array = (yours.hand + yours.draw + yours.discard).map(func(card): return card.id)
	all.sort()
	var spent: Array = made.piles().discard.filter(func(card): return card.used)
	var most := mini(size, deck.size() - used)
	if all != deck or spent.size() != used or yours.hand.size() != most or not yours.hand.any(Perks.is_play) or made.piles().deck != yours.draw.size():
		bad("match %d: hand %s, draw %s, discard %s, %d used" % [number, yours.hand, yours.draw, made.piles().discard, used])


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var count := int(args[0]) if args.size() > 0 else 1500
	var first := int(args[1]) if args.size() > 1 else 0
	var seen := {}
	var cards := 0
	for number in range(first, first + count):
		var dice := Dice.new("choices", number)
		var team := Teams.random(dice) if number % 4 else Teams.balanced()
		var size := 4 if "BIG HAND" in team.get("heads", []) else 3
		var made := Match.new(team, Teams.rival(number), number)
		var challenges := 0
		var deck: Array = team.cards.map(func(card): return card.id)
		deck.sort()
		var steps := 0
		while made.phase != P.OVER and steps < 3000:
			steps += 1
			var before: Array = made.score.duplicate()
			var hand: Array = made.plays()
			_cards(made, deck, size, challenges, number)
			cards += hand.size()
			for card in hand:
				var play: Dictionary = Rules.PLAYS[card.family]
				if card.low < play.low or card.low >= card.high or card.high > card.range_high or [card.turnover, card.loss, card.big_play, card.miss].min() < 0 or card.miss > 0 and card.family < 2 \
						or card.turnover + card.loss + card.big_play + card.miss > 100 or card.stamina > Rules.FULL or card.uses < 0 or card.uses > card.stamina or card.has("inside"):
					bad("match %d: %s" % [number, card])
			var stamina: Array = made._teams[0].offense_left.duplicate()
			var plays: int = made._teams[0].plays.size()
			var half: int = made.half
			var events := Any.choose(made, dice)
			if events and events[0].side == 0 and events[0].kind == "play" and made._teams[0].plays.size() == plays + 1:
				var played: Dictionary = hand.filter(func(c): return c.family == events[0].family and made._teams[0].uses.has(c.id))[0]
				if made.half != half:  # it ended the half, and everyone is full again
					if made._teams.any(func(one): return (one.offense_left + one.defense_left).min() < Rules.FULL):
						bad("match %d: someone is tired after the half" % number)
				elif stamina[played.family] - made._teams[0].offense_left[played.family] not in hand.filter(func(c): return c.family == played.family).map(func(c): return c.uses):
					bad("match %d: a play used what no card showed" % number)
			for event in events:
				seen[event.kind + " " + event.end] = seen.get(event.kind + " " + event.end, 0) + 1
				challenges += int(event.kind == "challenge")
			if made._teams.any(func(one): return (one.offense_left + one.defense_left).min() < 0 or (one.offense_left + one.defense_left).max() > Rules.FULL):
				bad("match %d: stamina out of range" % number)
			if (made.score[0] < before[0] or made.score[1] < before[1]) and not (events and events[0].kind == "challenge") or made.spot < 1 or made.spot > 100 or made.clock < 0 or made.down > 4 or made.to_go < 1 and made.phase == P.OFFENSE:
				bad("match %d: %s" % [number, made.scene()])
		if made.phase != P.OVER or made.score[0] == made.score[1] or challenges > team.cards.filter(func(card): return not Perks.is_play(card)).size():
			bad("match %d ended %s with %d challenges" % [number, made.scene(), challenges])
	print("RANDOM %d matches with random items, all finished, %d cards read, wrong: %d; every ending seen: %s" % [count, cards, wrong, seen])
	quit(1 if wrong else 0)
