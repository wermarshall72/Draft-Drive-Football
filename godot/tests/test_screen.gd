extends SceneTree
## Whole matches through the real screen without drawing it, and where everything stands: nothing on a choice may overlap or
## leave the safe area, with any coaches, at every size.   Godot --headless --path godot --script tests/test_screen.gd

const Main = preload("res://match_main.gd")
const Kit = preload("res://parts/kit.gd")
const Teams = preload("res://rules/teams.gd")
const Dice = preload("res://rules/dice.gd")
const P = preload("res://rules/match.gd").Phase
const SIZES := [Vector2(1280, 720), Vector2(960, 540), Vector2(2556, 1179)]

var wrong := {}
var kinds := {}


func _initialize() -> void:
	var main := Main.new()
	root.add_child(main)
	var screen = main.screen
	var shapes := 0
	for number in 120:
		main.lay_out(Kit.shape(SIZES[number % 3]))
		var dice := Dice.new("screen", number)
		var team := Teams.random(dice)
		if number % 2:
			team.challenge = true
		if number % 5 == 0:
			team.heads[0] = "BIG HAND"
		screen.start(number, team)
		for step in 1500:
			if screen.mode == "act":
				screen.skip()
				continue
			_layout(screen, number)
			shapes += 1
			var ids: Array = screen.buttons().map(func(one): return one.id)
			if screen.mode == "panel":
				var shout: String = screen.panels[0].shout
				if screen.game.phase == P.OVER and screen.panels.size() == 1:
					break
				if "challenge" in ids and dice.roll() < 0.7:
					kinds[shout] = true
					_challenge(screen, number)
				else:
					var answers: Array = screen.panels[0].answers
					screen.press(answers[dice.between(0, answers.size() - 1)].id)
			elif "challenge" in ids and dice.roll() < (0.5 if screen.game.phase == P.SCHEME else 0.02):
				kinds["missed field goal" if screen.game.phase == P.SCHEME else "play"] = true
				_challenge(screen, number)
			else:
				ids.erase("challenge")
				ids.erase("book")
				if ids and dice.roll() < 0.4:
					screen.press(ids[dice.between(0, ids.size() - 1)])
				else:
					screen.play(dice.between(0, screen.cards.size() - 1))
		if screen.game.phase != P.OVER:
			wrong["match %d never ended" % number] = true
	for one in wrong.keys().slice(0, 8):
		print("WRONG ", one)
	print("SCREEN 120 whole matches, %d layouts, challenges after %s, wrong: %d" % [shapes, kinds.keys(), wrong.size()])
	quit(1 if wrong else 0)


func _challenge(screen, number: int) -> void:
	var before: Dictionary = screen.game._undo
	screen.press("challenge")
	screen.skip()
	if screen.mode != "choose" or screen.game.phase != before.phase or screen.game.spot != before.spot or screen.cards.size() != before.teams[0].hand.size():
		wrong["match %d: a challenge led to %s, phase %d" % [number, screen.mode, screen.game.phase]] = true


func _layout(screen, number: int) -> void:
	var top = screen.top
	var things := []
	for one in screen.buttons():
		things.append([one.id, one.rect])
	for one in screen.coaches:
		things.append([one.name, one.rect])
	if screen.mode == "choose":
		for i in screen.cards.size():
			things.append(["card %d" % i, top.card_rect(i, screen.cards.size())])
	var room: Rect2 = top.safe.grow_individual(14, 0, 12, 0) if top.phone else top.safe  # as the approved PLAYBOOK button does
	for i in things.size():
		if not room.encloses(things[i][1]):
			wrong["match %d: %s leaves the screen, %s" % [number, things[i][0], things[i][1]]] = true
		for j in i:
			if things[i][1].intersects(things[j][1]):
				wrong["match %d: %s is on %s" % [number, things[i][0], things[j][0]]] = true
