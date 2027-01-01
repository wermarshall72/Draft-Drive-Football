extends RefCounted
## The boxes that open over a screen, which stays in sight behind them: PAUSED, SETTINGS, and a question before something is gone.

const Parts = preload("res://parts/screen_parts.gd")
const Kit = preload("res://parts/kit.gd")


class Box extends "res://screens/page.gd":
	const EDGE := 24.0

	func _init() -> void:
		super()
		z_index = 10  # over everything of the screen below

	## How large it is.
	func measure() -> Vector2:
		return Vector2(860, 520)

	func box() -> Rect2:
		return Rect2(((Vector2(size.x, 2 * p.safe.get_center().y) - measure()) / 2).round(), measure())

	func escape() -> void:
		host.close()

	func frame(p: Parts, words: String, about := "") -> void:
		p.draw_rect(Rect2(Vector2.ZERO, size), Color(0.03, 0.05, 0.05, 0.72))
		var r := box()
		p.panel(r)
		p.loud(words, r.position.x + 30, r.position.y + 42, 54, Parts.GOLD, -1, 12)
		Kit.text(p, Kit.BOLD, about, r.end.x - 20, r.position.y + 44, 22, Parts.QUIET, 1)


## A box with the settings in it: each has its name, what it does, and ON and OFF.
class Switches extends Box:
	func room() -> Rect2:  # where they are
		return Rect2()

	func switches() -> Array:  # [what it is called in the profile, its name, what it does]
		return ([["full_screen", "FULL SCREEN", "FILLS YOUR WHOLE SCREEN, WITH NO WINDOW."]] if host.has_full_screen else []) + [
			["keeps_log", "PLAYTEST LOG", "WRITES DOWN WHAT YOU DO, IN A FILE THAT STAYS ON THIS %s." % ("COMPUTER" if host.has_full_screen else "PHONE")]]

	func rows() -> int:  # how many the room is shared by
		return switches().size()

	func _row(i: int) -> Rect2:
		var tall := room().size.y / rows()
		return Rect2(room().position + Vector2(18, tall * i + tall / 2 - 81), Vector2(room().size.x - 34, 162))

	func spots() -> Array:
		var made := []
		for i in switches().size():
			var r := _row(i)
			for k in 2:
				made.append({id = ["set", switches()[i][0], k == 0], rect = Rect2(r.position.x + k * (r.size.x + 14) / 2, r.position.y + 82, (r.size.x - 14) / 2, 72)})
		return made

	func press(id: Array) -> void:
		if id and id[0] == "set":
			host.change_setting(id[1], id[2])

	func about(p: Parts, r: Rect2, name_: String, words: String) -> void:
		p.loud(name_, r.position.x + 2, r.position.y + 12, 27, Color.WHITE, -1, 0)
		p.stack([[words, Kit.BOLD, 20, Parts.QUIET]], Rect2(r.position.x + 2, r.position.y + 30, r.size.x, 44), -1, 0.9)

	func paint_switches(p: Parts) -> void:
		for i in switches().size():
			var one: Array = switches()[i]
			var r := _row(i)
			about(p, r, one[1], one[2])
		for spot in spots().filter(func(one): return one.id[0] == "set"):
			var on: bool = host.profile.get(spot.id[1]) == spot.id[2]
			p.wide_button(spot.rect, "ON" if spot.id[2] else "OFF", "", on, false, "", state(spot.id))


class Pause extends Switches:
	const HALF := 390.0

	func room() -> Rect2:
		var r := box()
		return Rect2(r.position.x + 22 + HALF + 26, r.position.y + 146, r.size.x - HALF - 74, r.size.y - 146 - EDGE)

	func rows() -> int:
		return 2

	func _buttons() -> Array:
		var made := []
		var at := box().position + Vector2(22, 92)
		for one in [["keep", "KEEP PLAYING"], ["collection", "COLLECTION"], ["menu", "RETURN TO MENU"], ["quit", "QUIT RUN"]]:
			var tall := 110.0 if one[0] == "keep" else 82.0
			made.append({id = [one[0]], text = one[1], rect = Rect2(at, Vector2(HALF, tall))})
			at.y += tall + 16
		return made

	func spots() -> Array:
		return _buttons() + super()

	func press(id: Array) -> void:
		match id[0] if id else "":
			"keep": host.close()
			"collection": host.open("collection")
			"menu": host.to_menu()
			"quit": host.open("ask", {title = "QUIT THIS RUN?", text = "IT WILL BE GONE FOR GOOD.", yes = "QUIT RUN", no = "KEEP PLAYING",
				then = host.open.bind("ask", {title = "ARE YOU SURE?", text = "THIS CAN'T BE UNDONE.", yes = "YES, QUIT RUN", no = "KEEP PLAYING", then = host.quit_run})})
			_: super(id)

	func paint(p: Parts) -> void:
		frame(p, "PAUSED", host.about_run())
		for one in _buttons():
			p.wide_button(one.rect, one.text, "", one.id == ["keep"], false, "", state(one.id), Parts.BAD if one.id == ["quit"] else Parts.BLUE)
		var side := room().grow_individual(0, 54, 0, 0)
		p.poly(p.cut(side, 9), Parts.WELL)
		p.loud("SETTINGS", side.position.x + 18, side.position.y + 28, 30, Parts.GOLD, -1, 0)
		paint_switches(p)
		if switches().size() < rows():  # an iPhone has one setting, and room for a word on saving
			about(p, _row(1), "YOUR RUN", "IT IS SAVED AFTER EVERY CHOICE. CONTINUE IT ANY TIME FROM THE MENU.")


class Settings extends Switches:
	func measure() -> Vector2:
		return Vector2(600, 220 + 176 * switches().size())

	func room() -> Rect2:
		var r := box()
		return Rect2(r.position.x + 22, r.position.y + 90, r.size.x - 44, r.size.y - 90 - 72 - EDGE - 18)

	func _done() -> Rect2:
		return Rect2(box().position + Vector2(22, box().size.y - 72 - EDGE), Vector2(box().size.x - 44, 72))

	func spots() -> Array:
		return [{id = ["close"], rect = _done()}] + super()

	func press(id: Array) -> void:
		if id == ["close"]:
			host.close()
		super(id)

	func paint(p: Parts) -> void:
		frame(p, "SETTINGS")
		p.poly(p.cut(room(), 9), Parts.WELL)
		paint_switches(p)
		p.wide_button(_done(), "DONE", "", true, false, "", state(["close"]))


## {title, text, yes, no, then (what "yes" does)}. The gold button is the safe one.
class Ask extends Box:
	func measure() -> Vector2:
		return Vector2(760, 296)

	func _button(which: String) -> Rect2:
		var r := box()
		var wide := (r.size.x - 44 - 20) / 2
		return Rect2(r.position.x + 22 + (wide + 20 if which == "yes" else 0.0), r.end.y - EDGE - 82, wide, 82)

	func spots() -> Array:
		return ["no", "yes"].map(func(which): return {id = [which], rect = _button(which)})

	func press(id: Array) -> void:
		if id in [["no"], ["yes"]]:
			host.close()  # so a second question lies over what the first one did
		if id == ["yes"]:
			with.then.call()

	func paint(p: Parts) -> void:
		var r := box()
		frame(p, with.title)
		p.stack([[with.text, Kit.BOLD, 26, Color.WHITE]], Rect2(r.position + Vector2(30, 82), Vector2(r.size.x - 60, 88)), -1, 1.0, 1.1)
		for which in ["no", "yes"]:
			p.wide_button(_button(which), with[which], "", which == "no", false, "", state([which]), Parts.BAD)
