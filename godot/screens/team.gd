extends "res://screens/page.gd"
## YOUR TEAM: its name, typed in, and its color, on a helmet that shows both.

const Profile = preload("res://saving/profile.gd")

var field := LineEdit.new()
var color := ""


func _init() -> void:
	super()
	field.max_length = Profile.LONGEST
	field.mouse_filter = MOUSE_FILTER_IGNORE
	field.placeholder_text = "PRESS AND TYPE"
	field.caret_blink = false
	for look_ in ["normal", "focus"]:
		field.add_theme_stylebox_override(look_, StyleBoxEmpty.new())
	field.add_theme_font_override("font", Parts.lean)
	field.add_theme_font_size_override("font_size", 42)
	field.add_theme_color_override("font_color", Color.WHITE)
	field.add_theme_color_override("font_placeholder_color", Color("8d97a0"))
	field.add_theme_color_override("caret_color", Parts.GOLD)
	field.add_theme_constant_override("caret_width", 5)
	field.text_changed.connect(_typed)
	field.text_submitted.connect(func(_words): field.release_focus())
	add_child(field)


func look() -> void:
	if not color:
		color = host.profile.color
		field.text = host.profile.name
		if host.has_full_screen:  # an iPhone's keys come up only when they are asked for
			press(["name"])
	var r := _places().name as Rect2
	field.position = r.position + Vector2(22, 0)
	field.size = r.size - Vector2(34, 0)


func _typed(words: String) -> void:  # only letters a name can have, and capitals
	var kept := "".join(Array(words.to_upper().split("")).filter(func(letter): return letter in Profile.LETTERS))
	if kept != words:
		var at := field.caret_column - (words.length() - kept.length())
		field.text = kept
		field.caret_column = at
	refresh()


# -- pressing --------------------------------------------------------------------------------


func _places() -> Dictionary:
	var s := p.safe
	var y := s.position.y + p.top_tall() + 14
	var made := {left = Rect2(s.position.x, y, 470, s.end.y - 6 - y), done = Rect2(s.end.x - 8 - 320, s.end.y - 78, 320, 72)}
	var x: float = made.left.end.x + 22
	made.top = Rect2(x, y, s.end.x - 8 - x, 128)
	made.name = Rect2(x + 14, y + 44, made.top.size.x - 26, 70)
	made.colors = Rect2(x, y + 142, made.top.size.x, made.done.position.y - 14 - y - 142)
	return made


func _color_rect(i: int) -> Rect2:
	var area: Rect2 = _places().colors
	var cell := Vector2((area.size.x - 26 - 50) / 6, (area.size.y - 44 - 22) / 2)
	return Rect2(area.position + Vector2(14 + i % 6 * (cell.x + 10), 44 + i / 6 * (cell.y + 10)), cell)


func spots() -> Array:
	return ([{id = ["done"], rect = _places().done}] if Profile.clean(field.text) else []) + [{id = ["name"], rect = _places().name}] + range(12).map(func(i): return {id = ["color", Profile.COLORS[i]], rect = _color_rect(i)})


func press(id: Array) -> void:
	if id == ["name"]:
		field.grab_focus()
		field.edit()
		field.caret_column = field.text.length()
		return
	field.release_focus()
	if id and id[0] == "color":
		color = id[1]
		redraw()
	elif id == ["done"]:
		host.set_team(Profile.clean(field.text), color)


func escape() -> void:
	if host.profile.name:
		host.close()


# -- drawing ---------------------------------------------------------------------------------


func paint(p: Parts) -> void:
	var at := _places()
	var shade := Color(color)
	var name_ := Profile.clean(field.text)
	p.turf()
	p.title("YOUR TEAM", "ITS NAME AND ITS COLOR")
	var left: Rect2 = at.left
	p.panel(left)
	p.draw_colored_polygon(p.strip(left, 2, left.size.y - 86), Color("1b7033"))
	for i in 5:
		p.draw_line(Vector2(left.position.x + 50 + i * 100, left.position.y + 4), Vector2(left.position.x + 46 + i * 100, left.end.y - 90), Color(1, 1, 1, 0.25), 3)
	p.big_helmet(Vector2(left.get_center().x, left.position.y + (left.size.y - 86) * 0.52), minf(330, left.size.y - 130), shade)
	p.name_band(left, left.size.y - 80, 58, name_ if name_ else "YOUR TEAM", shade, 42)
	p.section(at.top)
	p.loud("NAME", at.top.position.x + 18, at.top.position.y + 22, 26, Parts.GOLD)
	Kit.text(p, Kit.BOLD, "UP TO %d LETTERS" % Profile.LONGEST, at.top.end.x - 14, at.top.position.y + 22, 21, Parts.QUIET, 1)
	p.poly(p.cut(at.name, 9), Parts.WELL, Color.WHITE, 3)
	p.section(at.colors)
	p.loud("COLOR", at.colors.position.x + 18, at.colors.position.y + 22, 26, Parts.GOLD)
	for i in 12:
		var r := _color_rect(i)
		var hue: String = Profile.COLORS[i]
		if hue == color:
			p.poly(p.cut(r.grow(6), 9), Parts.GOLD)
		p.poly(p.cut(r, 8), Color(hue).lightened(0.12 if state(["color", hue]) else 0.0), Color.WHITE, 3)
	p.wide_button(at.done, "DONE" if name_ else "TYPE A NAME", "", true, not name_, "", state(["done"]))
