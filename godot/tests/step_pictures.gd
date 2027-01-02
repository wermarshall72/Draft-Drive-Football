extends SceneTree
## The moments the coaches, coin, Challenge, three and four cards, tired chances, and try-out page add, at one size.
##     SHOTS_TO=folder Godot --path godot --script tests/step_pictures.gd -- 1280x720 | 960x540 | iphone-2556x1179

const Main = preload("res://match_main.gd")
const Kit = preload("res://parts/kit.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")
const Perks = preload("res://rules/perks.gd")
const SEVEN := {heads = ["RUN HEAVY", "WEAR DOWN"], assistants = ["OPEN FIELD", "BALL-SECURITY CLINIC", "FOURTH-QUARTER CONDITIONING", "PASS BLANKET", "AIR SHOW"]}
const FLAG := 99  # the id of a Challenge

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
	var made := Kit.shape(Vector2(room.size))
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


## "moving": just as it is, with cards on their way.
func _save(name: String, moving := false) -> void:
	count += 1
	if moving:
		screen._redraw()
	elif screen.visible:
		screen.settle()
	await process_frame
	RenderingServer.force_draw(false)
	RenderingServer.force_draw(false)
	room.get_texture().get_image().save_png(folder.path_join("%s-%s.png" % [name, size_name]))


func _team(changes := {}) -> Dictionary:
	var made := Teams.whole(Teams.balanced()).merged(changes, true)
	if changes.has("challenges"):
		made.cards = made.cards.duplicate()
		for i in changes.challenges:
			made.cards.append(Teams.special("CHALLENGE", FLAG + i))
	return made


## Your drive: one card of each play (the hand holds the first three, or all four), at this spot and down. A Challenge in the deck is the second card of the hand.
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
	var flags: Array = cards.filter(func(card): return card.id >= FLAG)
	team.hand = ([cards[0]] + flags + [cards[6], cards[4], cards[9]] if flags else [cards[0], cards[4], cards[6], cards[9]]).slice(0, team.hand_size)
	team.draw = cards.filter(func(card): return card not in team.hand)
	team.draw.reverse()
	team.discard = []
	team.offense_left[2] = _of(60)
	screen.panels = []
	screen.cards = []
	_look(-1)
	screen._go_on()
	screen.flash = {}


func _defend(changes: Dictionary) -> void:
	screen.start(changes.get("number", 8), _team(changes))
	screen.game.start_with(Match.YOU)
	screen.game.kick()
	screen.game._teams[0].last_scheme = 1
	screen.game._teams[0].defense_left = changes.get("left", [100, 70, 100, 100]).map(_of)
	screen.game._undo = {}
	screen.cards = []
	_look(-1)
	screen._go_on()


## A percent as the match counts it.
static func _of(percent: float) -> int:
	return roundi(percent * Match.Rules.FULL / 100)


## The rival's drive, at the moment this play of it (from 0) has ended. Looks for a match where the drive is that long.
func _rival_drive(changes: Dictionary, leader: int, play: int) -> void:
	for number in 200:
		_defend(changes.merged({number = number}, true))
		screen.play(leader)
		if screen.queue.size() > play + 1 and screen.queue.slice(0, play + 1).all(func(event): return event.kind == "play"):
			break
	for i in play:
		_finish()
		screen._next()
	_finish()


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
			main.try_out.team[side + "_stamina"][family] = [60, 50, 40, 40][family]
	# every size of every upgrade, one row each, picked by pressing the cell as you would
	for tab in [2, 3]:
		main.try_out.tab = tab
		for kind in (["POWER", "BIG PLAY", "STAMINA"] if tab == 2 else ["POWER", "TURNOVER", "STAMINA"]):
			for family in Perks.TABLE[["PLAYER", "DEFENDER"][tab - 2]].keys().filter(func(name): return name.begins_with(kind)).size():
				var wanted: String = kind + ["", " 2", " 3", " 4"][family]
				for press in 20:
					if main.try_out.team[["offense", "defense"][tab - 2] + "_upgrades"][family] == [wanted]:
						break
					main.try_out.cells().filter(func(cell): return cell.get("label", "") == "UPGRADE")[family].do.call()
				if main.try_out.team[["offense", "defense"][tab - 2] + "_upgrades"][family] != [wanted]:
					print("CHECK the try-out page can't pick ", wanted)
			main.try_out.page.queue_redraw()
			await _save("try-out-sizes-%s-%s" % [main.try_out.TABS[tab].to_lower(), kind.to_lower().replace(" ", "-")])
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
	# a Challenge in hand: not now, and lit beside the kicks
	_drive(SEVEN.merged({challenges = 1}), 64, 4)
	await _save("challenge-not-now")
	_look(1)
	await _save("challenge-not-now-picked")
	_drive(SEVEN.merged({challenges = 1}), 30, 3)
	screen.game._dice = Fixed.new(0.06, 0.0)
	screen.play(2)
	screen.skip()
	_look(-1)
	await _save("challenge-lit")
	_look(1)
	await _save("challenge-lit-picked")
	screen.game.spot = 64
	screen._go_on()
	_look(1)
	await _save("challenge-seven-kicks")
	_look(2)
	await _save("challenge-seven-kicks-play")
	_drive(SEVEN.merged({challenges = 2, heads = ["BIG HAND", "RUN WALL"]}, true))
	await _save("challenge-two-in-hand")
	_defend(SEVEN)
	await _save("schemes-seven-calm")
	_look(0)
	await _save("schemes-seven-lit")
	_defend(SEVEN.merged({heads = ["SAME PLAY", "SAME DEFENSE"], assistants = ["IRON LUNGS", "RUN STUFFERS", "FRONT SEVEN FILM"], defense_stamina = [40, 60, 60, 40]}, true))
	_look(1)
	await _save("schemes-same-defense")
	# four defenders, from nearly empty to full, and scheme upgrades in words
	_defend({defense_stamina = [40, 60, 50, 40], left = [12, 40, 65, 90], defense_upgrades = [["SCHEME"], ["SCHEME", "SCHEME", "SCHEME"], [], ["STAMINA 4"]]})
	await _save("schemes-stamina")
	for card in 4:
		_look(card)
		await _save("schemes-stamina-picked-%d" % (card + 1))
	for level in [60, 50, 40]:  # one card picked with each
		_drive({offense_stamina = [level, level, level, level]})
		_look(1)
		await _save("stamina-%d" % level)
	_drive({offense_stamina = [40, 40, 40, 40]})
	_look(0)
	await _save("stamina-iron-man")
	_look(2)
	await _save("stamina-bad-tired")
	# a very tired player: with no bars left, a weak one shows 0 power, and his window still has both ends
	for power in [40, 60]:
		_drive({offense = [power, power, power, power], offense_perks = ["CLUTCH", "HOME RUN", "SURE HANDS", "WILD CARD"]})
		for left in [25, 0]:
			screen.game._teams[0].offense_left = [left, left, left, left].map(_of)
			screen._go_on()
			_look(1)
			await _save("very-tired-%d-power-%s" % [power, ["no-bars", "1-bar"][left / 25]])
	# the color from red to green, and half bars
	_drive({cards = Teams.balanced().cards.duplicate(true), heads = ["BIG HAND", "RUN WALL"]})
	for step in 3:
		screen.game._teams[0].offense_left = [[5, 13, 25, 38], [45, 50, 62, 70], [75, 88, 95, 100]][step].map(_of)
		screen._go_on()
		_look(-1)
		await _save("stamina-colors-%d" % (step + 1))
	# the best there is: nothing costs a player or a defender with 100 stamina anything
	_drive({offense_perks = ["CLUTCH", "HOME RUN", "SURE HANDS", "WILD CARD"], offense_stamina = [100, 100, 100, 100]})
	_look(1)
	await _save("stamina-100")
	_defend({defense_stamina = [100, 100, 100, 100]})
	_look(0)
	await _save("schemes-stamina-100")
	# your leader gets tired as their drive goes on: early, late, nearly empty, and never
	for one in [["early", 0, 50, {}], ["late", 5, 50, {}], ["nearly-empty", 2, 40, {left = [100, 42, 100, 100]}], ["100", 4, 100, {}]]:
		_rival_drive({defense_stamina = [one[2], one[2], one[2], one[2]]}.merged({left = [100, 100, 100, 100]}).merged(one[3], true), 1, one[1])
		await _save("rival-drive-" + one[0])
	# BROKEN RECORD after an Inside Run, for a tired player
	_drive({offense_perks = ["BROKEN RECORD", "HOME RUN", "CLUTCH", "WILD CARD"]})
	screen.game._teams[0].hand = screen.game._teams[0].team.cards.slice(0, 3)
	screen.game._teams[0].plays = [0]
	screen.game._teams[0].offense_left[0] = _of(45)
	screen._go_on()
	for card in [0, 2]:
		_look(card)
		await _save("broken-record-%d" % (card + 1))
	# exact power: 52, then over 100
	for one in [[52, 50, ["POWER"]], [108, 90, ["POWER 4", "POWER 4", "POWER"]]]:
		_drive({offense = [one[1], one[1], one[1], one[1]], offense_upgrades = [one[2], one[2], one[2], one[2]]})
		_look(1)
		await _save("power-%d" % one[0])
	# a big play chance near 100%
	_drive({big_play = [0, 3, 0, 0], offense_upgrades = [8, 10, 16, 0].map(func(count): return range(count).map(func(_i): return "BIG PLAY 4"))})
	for card in 3:
		_look(card)
		await _save("big-play-near-100-%d" % (card + 1))
	# every special card, the three lines at a time, with its moment and without
	for moment in [false, true]:
		for three in [["GROWS", "REPEAT", "RED ZONE"], ["WEAR DOWN", "FRESH LEGS", "SWITCH"], ["COPIES", "LAST 2:00", "FRESH LEGS"]]:
			var deck := {cards = Teams.balanced().cards.duplicate(true)}
			for i in 3:
				deck.cards[[0, 4, 6][i]].effect = three[i]
			_drive(deck, 84 if moment else 42, 2, 90 if moment else 312)
			if moment:
				screen.game._teams[0].plays = [1]
				for i in 3:
					screen.game._teams[0].uses[deck.cards[[0, 4, 6][i]].id] = 3
				screen._go_on()
			_look(1)
			await _save("play-cards-%s%s" % [three[0].to_lower().replace(" ", "-"), "-lit" if moment else ""])
	# the coaches whose words changed
	_drive({heads = ["SAME PLAY", "SAME DEFENSE"], assistants = ["IRON LUNGS", "VERTICAL THREAT", "FOURTH-QUARTER CONDITIONING"]})
	for coach in range(1, 5):
		_look(-1, coach)
		await _save("coach-box-%d" % coach)
	_defend({heads = ["SAME PLAY", "SAME DEFENSE"], defense_perks = ["STUBBORN", "STUBBORN", "STUBBORN", "STUBBORN"]})
	_look(1)
	await _save("scheme-same-stubborn")
	# extra big play chance, rested and with half his stamina gone; then a Ball Hawk who led the last drive
	for tired in [false, true]:
		_drive({big_play = [0, 3, 0, 0], offense_upgrades = [[], ["BIG PLAY", "BIG PLAY 2"], [], []], heads = ["RUN HEAVY", "TAKEAWAYS"], assistants = ["OPEN FIELD"]})
		screen.game._teams[0].offense_left[1] = _of(50 if tired else 100)
		screen._go_on()
		_look(1)
		await _save("big-play-" + ["rested", "tired"][int(tired)])
	_defend({heads = ["RUN HEAVY", "TAKEAWAYS"], defense_perks = ["LAST STAND", "BALL HAWK", "SHAPESHIFTER", "BRUISER"], defense_upgrades = [[], ["TURNOVER"], [], []]})
	await _save("scheme-again-calm")
	_look(1)
	await _save("scheme-again-picked")
	# a Shapeshifter's yards are his perk's line, and the gold line is only for what else adds to them
	for more in ["alone", "upgrade", "wear-down"]:
		_defend({defense_perks = ["LAST STAND", "BALL HAWK", "SHAPESHIFTER", "BRUISER"], defense_upgrades = [[], [], ["SCHEME"] if more == "upgrade" else [], []]})
		screen.game._teams[0].wear_down = 4 if more == "wear-down" else 0
		for picked in [-1, 2]:
			screen._go_on()
			_look(picked)
			await _save("shapeshifter-%s-%s" % [more, "calm" if picked < 0 else "picked"])
	# Big Hand's four cards, with everything at once
	var four := SEVEN.merged({heads = ["BIG HAND", "RUN WALL"], offense_stamina = [40, 50, 60, 50]}, true)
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
	_drive(SEVEN.merged({challenges = 1}))
	screen.game._dice = Fixed.new(0.0, 0.0)
	screen.play(2)
	screen.skip()
	await _save("challenge-turnover")
	_look(0)
	await _save("challenge-turnover-picked")
	_look(-1)
	screen.press("go")
	await _save("challenge-schemes")
	_look(4)
	await _save("challenge-schemes-picked")
	screen.play(4)
	await _save("challenge-undone")
	screen.skip()
	screen.press("discard")
	await _save("discard-used")
	screen.press("close")
	_drive(SEVEN.merged({challenges = 1}), 64, 4)
	screen.game._kicks = Fixed.new(0.99, 0.0)
	screen.press("field_goal")
	screen.skip()
	await _save("challenge-missed-kick")
	await _moving()
	# the discard pile with one card, twelve, and more than have room for their words
	for many in [0, 1, 12, 21]:
		_drive(SEVEN.merged({cards = range(25).map(func(i): return {id = i + 1, family = i * 7 % 4, effect = ["", "FRESH LEGS", "SWITCH", "", "WEAR DOWN"][i % 5], upgrades = ["WINDOW"] if i % 3 == 0 else []})}))
		var mine = screen.game._teams[0]
		mine.discard = mine.team.cards.filter(func(card): return card not in mine.hand).slice(0, many)
		mine.draw = mine.team.cards.filter(func(card): return card not in mine.hand and card not in mine.discard)
		screen._rest()
		screen.press("discard")
		await _save("discard-%d" % many)
		screen.press("close")
	_drive(SEVEN.merged({challenges = 1}), 99, 1)
	screen.game._dice = Fixed.new(0.5, 0.99)
	screen.play(2)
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


## Cards on their way, a moment at a time: a played one and the next, a Challenge and the play it undid, the discard pile going back into the deck, and a new hand.
func _moving() -> void:
	var step := func(seconds: float):
		for i in 20:
			screen._process(seconds / 20)
	var until := func(ready: Callable):
		for i in 400:
			if ready.call():
				return
			screen._process(0.01)
		print("CHECK a card never moved")
	_drive(SEVEN.merged({challenges = 1}))
	for short in [false, true]:
		var name := "moving-shuffle" if short else "moving-play"
		if short:
			var mine = screen.game._teams[0]
			mine.discard += mine.draw
			mine.draw = []
			screen._rest()
		screen.game._dice = Fixed.new(0.99, 0.3)
		screen.play(2)
		until.call(func(): return not screen.leaving.is_empty())
		step.call(0.13)
		await _save(name + "-1", true)
		until.call(func(): return screen.mode == "choose")
		for i in 4:
			step.call(0.09)
			await _save("%s-%d" % [name, i + 2], true)
		screen._rest()
	screen.play(1)
	until.call(func(): return screen.mode == "choose")
	for i in 3:
		step.call(0.1)
		await _save("moving-challenge-%d" % (i + 1), true)
	screen._rest()
	screen.game._new_drive(Match.YOU, 30)
	screen._hand_ids = []
	screen._last = ""
	screen.cards = []
	screen._go_on()
	for i in 5:
		step.call(0.1)
		await _save("moving-new-drive-%d" % (i + 1), true)


class Fixed:
	var chance: float
	var place: float
	func _init(roll_: float, place_: float) -> void:
		chance = roll_
		place = place_
	func roll() -> float: return chance
	func between(low: int, high: int) -> int: return roundi(lerpf(low, high, place))
