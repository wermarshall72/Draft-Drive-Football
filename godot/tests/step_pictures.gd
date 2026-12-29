extends SceneTree
## The moments the coaches, coin, Challenge, three and four cards, tired chances, and try-out page add, at one size.
##     SHOTS_TO=folder Godot --path godot --script tests/step_pictures.gd -- 1280x720 | 960x540 | iphone-2556x1179

const Main = preload("res://match_main.gd")
const Kit = preload("res://parts/kit.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
const SEVEN := {heads = ["RUN HEAVY", "WEAR DOWN"], assistants = ["OPEN FIELD", "BALL-SECURITY CLINIC", "FOURTH-QUARTER CONDITIONING", "PASS BLANKET", "AIR SHOW"], challenge = true}

var room := SubViewport.new()
var main: Control
var screen
var folder := OS.get_environment("SHOTS_TO")
var size_name: String
var count := 0


func _initialize() -> void:
	size_name = OS.get_cmdline_user_args()[0]
	var numbers := size_name.trim_prefix("iphone-").split("x")
	room.size = Vector2i(int(numbers[0]), int(numbers[1]))
	var made := Main.shape(Vector2(room.size))
	room.size_2d_override = Vector2i(made[0])
	room.size_2d_override_stretch = true
	room.msaa_2d = Viewport.MSAA_4X
	room.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(room)
	main = Main.new()
	room.add_child(main)
	main.lay_out(made)
	screen = main.screen
	await process_frame  # a node starts its own clock when it is ready, so stop it after that
	screen.set_process(false)
	await _all()
	for problem in Kit.problems:
		print("CHECK ", size_name, " ", problem)
	print("PICTURES ", size_name, " ", count)
	quit()


func _save(name: String) -> void:
	count += 1
	if screen.visible:
		screen.settle()
	await process_frame
	RenderingServer.force_draw(false)
	RenderingServer.force_draw(false)
	room.get_texture().get_image().save_png(folder.path_join("%s-%s.png" % [name, size_name]))


func _team(changes := {}) -> Dictionary:
	return Teams.whole(Teams.balanced()).merged(changes, true)


## Your drive: one card of each play (the hand holds the first three, or all four), at this spot and down.
func _drive(changes: Dictionary, spot := 42, down := 2, clock := 312) -> void:
	screen.start(8, _team(changes))
	screen.game.start_with(Match.YOU)
	screen.game._new_drive(Match.YOU, spot)
	var game = screen.game
	game.down = down
	game.to_go = mini(4 if down == 4 else 6, 100 - spot)
	game.clock = clock
	game.score = [7, 3]
	var team = game._teams[0]
	var cards: Array = team.team.cards
	team.hand = [cards[0], cards[4], cards[6], cards[9]].slice(0, team.hand_size)
	team.half_bars[2] -= 3
	screen.panels = []
	screen.cards = []
	_look(-1)
	screen._go_on()
	screen.flash = {}


func _defend(changes: Dictionary) -> void:
	screen.start(8, _team(changes))
	screen.game.start_with(Match.YOU)
	screen.game.kick()
	screen.game._teams[0].last_scheme = 1
	screen.game._undo = {}
	screen.cards = []
	_look(-1)
	screen._go_on()


func _look(card: int, coach := -1) -> void:
	screen.pointer = Vector2(-1, -1)
	screen._pick(card, coach)


func _finish() -> void:  # everything now playing, to its last moment
	screen.time = screen._times(screen.queue[0])[0]
	screen._known(screen.queue[0])


func _all() -> void:
	seed(4)
	main.show_try_out()
	for random in [false, true]:
		for tab in 5:
			if tab == 0 and random:
				main.try_out.surprise()
				main.try_out.playing = true
			main.try_out.tab = tab
			main.try_out.page.queue_redraw()
			if random or tab in [0, 2]:
				await _save("try-out-%d-%s%s" % [tab + 1, main.try_out.TABS[tab].to_lower().replace(" ", "-"), "" if random else "-clear"])
	main.try_out.clear()
	for family in 4:
		for side in ["offense", "defense"]:
			main.try_out.team[side + "_stamina"][family] = ["GOOD", "NORMAL", "BAD", "BAD"][family]
			main.try_out.team[side + "_upgrades"][family] = [["STAMINA"], ["STAMINA"], ["STAMINA"], []][family]
	for tab in [2, 3]:
		main.try_out.tab = tab
		main.try_out.page.queue_redraw()
		await _save("try-out-stamina-" + main.try_out.TABS[tab].to_lower())
	main.show_match()
	screen.start(8, _team(SEVEN))
	await _save("toss-1-call")
	for call in ["heads", "tails"]:
		screen.start(8, _team())
		screen.press(call)
		screen.time = 0.4
		if call == "heads":
			await _save("toss-2-spin")
		screen.skip()
		await _save("toss-3-" + ("won" if screen.game.phase == Match.Phase.CHOICE else "lost"))
	_drive({})
	_look(1)
	await _save("sideline-none")
	_drive({heads = ["RUN HEAVY", "TAKEAWAYS"]})
	await _save("sideline-two-calm")
	_look(1)
	await _save("sideline-two-lit")
	_drive(SEVEN)
	await _save("sideline-seven-calm")
	for card in [1, 2]:
		_look(card)
		await _save("sideline-seven-lit-" + ["", "run", "pass"][card])
	_look(-1, 0)
	await _save("sideline-head-coach-box")
	_look(-1, 4)
	await _save("sideline-assistant-box")
	_drive(SEVEN.merged({assistants = ["TWO-MINUTE DRILL", "VERTICAL THREAT", "GO-FOR-IT COACH", "BALANCED ATTACK", "FRONT SEVEN FILM"], heads = ["4TH DOWN", "SAME DEFENSE"]}, true), 64, 4)
	await _save("sideline-seven-kicks")
	screen.game._undo = {teams = []}
	_look(2)
	await _save("challenge-seven-kicks")
	_drive({challenge = true}, 64, 4)
	screen.game._undo = {teams = []}
	await _save("challenge-no-coaches")
	_defend(SEVEN)
	await _save("schemes-seven-calm")
	_look(0)
	await _save("schemes-seven-lit")
	_defend(SEVEN.merged({heads = ["SAME PLAY", "SAME DEFENSE"], assistants = ["IRON LUNGS", "RUN STUFFERS", "FRONT SEVEN FILM"], defense_stamina = ["BAD", "GOOD", "GOOD", "BAD"]}, true))
	_look(1)
	await _save("schemes-tired-saved")
	_defend({defense_stamina = ["BAD", "GOOD", "NORMAL", "BAD"]})
	await _save("schemes-stamina")
	for card in 2:
		_look(card)
		await _save("schemes-used-again-" + ["bad", "good"][card])
	for level in ["GOOD", "NORMAL", "BAD"]:  # one card picked with each
		_drive({offense_stamina = [level, level, level, level]})
		_look(1)
		await _save("stamina-" + level.to_lower())
	_drive({offense_stamina = ["BAD", "BAD", "BAD", "BAD"]})
	_look(0)
	await _save("stamina-iron-man")
	_look(2)
	await _save("stamina-bad-tired")
	# extra big play chance, rested and with 2 bars lost; then a scheme used again, whose Ball Hawk is tired
	for tired in [false, true]:
		_drive({big_play = [0, 3, 0, 0], offense_upgrades = [[], ["BIG PLAY", "BIG PLAY", "BIG PLAY"], [], []], heads = ["RUN HEAVY", "TAKEAWAYS"], assistants = ["OPEN FIELD"]})
		screen.game._teams[0].half_bars[1] = 4 if tired else 8
		screen._go_on()
		_look(1)
		await _save("big-play-" + ["rested", "tired"][int(tired)])
	_defend({heads = ["RUN HEAVY", "TAKEAWAYS"], defense_perks = ["LAST STAND", "BALL HAWK", "SHAPESHIFTER", "BRUISER"], defense_upgrades = [[], ["TURNOVER"], [], []]})
	await _save("scheme-again-calm")
	_look(1)
	await _save("scheme-again-picked")
	# Big Hand's four cards, with everything at once
	var four := SEVEN.merged({heads = ["BIG HAND", "RUN WALL"], offense_stamina = ["BAD", "NORMAL", "GOOD", "NORMAL"]}, true)
	four.cards = Teams.balanced().cards.duplicate(true)
	for i in four.cards.size():
		four.cards[i].effect = ["COPIES", "", "WEAR DOWN", "", "GROWS", "", "FRESH LEGS", "", "", "LAST 2:00"][i]
		four.cards[i].upgrades = ["WINDOW"] if i in [0, 4, 9] else []
	_drive(four)
	await _save("four-calm")
	for card in [0, 3]:
		_look(card)
		await _save("four-picked-%d" % (card + 1))
	_drive(four, 64, 4)
	_look(3)
	await _save("four-kicks")
	# a play that lands, and a play you want back
	_drive(SEVEN)
	screen.game._dice = Fixed.new(0.7, 0.13)
	screen.play(1)
	_finish()
	await _save("sideline-play-lands")
	_drive(SEVEN)
	screen.game._dice = Fixed.new(0.0, 0.0)
	screen.play(2)
	screen.skip()
	await _save("challenge-turnover")
	screen.press("challenge")
	screen.time = 0.3
	await _save("challenge-undone")
	_drive(SEVEN, 99, 1)
	screen.game._dice = Fixed.new(0.5, 0.99)
	screen.play(1)
	screen.skip()
	screen.bits = []
	await _save("challenge-touchdown")
	screen.press("two")
	screen.game._dice = Fixed.new(0.0, 0.0)
	screen.play(0)
	screen.skip()
	await _save("challenge-two-missed")
	_defend(SEVEN)
	screen.play(1)
	for i in 2:
		if screen.queue.size() > 1:
			screen._known(screen.queue[0])
			screen._next()
	if screen.mode == "act":
		_finish()
	await _save("sideline-their-play")
	screen.skip()
	await _save("sideline-their-drive-ends")
	# their list with SLOWED and STOPPED!, then a failed 4th down
	_defend({})
	screen.play(0)
	var events: Array = screen.queue
	var one: Dictionary = events[0].duplicate(true)
	one.merge({kind = "play", side = 1, family = 0, result = "gain", end = "", perk = "", perk_on = false, helpers = []}, true)
	screen.queue = []
	for yards in [2, 6, 4]:
		var to_go: int = [10, 8, 9][screen.queue.size()]
		var next := one.duplicate(true)
		next.before.merge({down = screen.queue.size() + 1, to_go = to_go}, true)
		next.merge({yards = yards, landed = yards, matchup = Match.Rules.matchup(0, 0, yards, to_go)}, true)
		screen.queue.append(next)
	screen.plays = []
	screen._begin()
	for i in 2:
		screen._known(screen.queue[0])
		screen._next()
	_finish()
	await _save("slowed-list")


class Fixed:
	var chance: float
	var place: float
	func _init(roll_: float, place_: float) -> void:
		chance = roll_
		place = place_
	func roll() -> float: return chance
	func between(low: int, high: int) -> int: return roundi(lerpf(low, high, place))
