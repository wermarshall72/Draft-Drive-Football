extends "res://parts/parts.gd"
## The parts the screens around the match share, on top of the match's own: badges, pictures of what the shop sells, stats, the season, and
## the shop's top row. Like the match's, a part is given what to show and knows no rules.

const Items = preload("res://rules/shop_items.gd")

const LIT := Color("77858f")  # behind a coach you picked
const WON := Color("14753a")
const LOST := Color("b0231f")
const STAMP := Color("8b969f")
const STEEL := Color("4b5863")
const PLUM := Color("6b46b8")
const ORANGE := Color("d96c00")
const TEAL := Color("0f7c86")
const FLAG := Color("a81a17")
const RARITY := {"COMMON": Color("cfd6de"), "UNCOMMON": Color("35d06f"), "RARE": Color("3fa2ff"), "VERY RARE": Color("c07bff")}
## What each kind of offer is called on it, and its color where it has no side: everything for your offense is red, everything for your defense
## blue.
const KINDS := {"UPGRADE": ["PLAYER UPGRADE", RED], "ASSISTANT": ["ASSISTANT COACH", RED], "TRANSFER": ["TRANSFER", RED], "BYE WEEK": ["BYE WEEK", TEAL], "NEW PLAY": ["NEW PLAY", RED],
	"SCHEME": ["SCHEME UPGRADE", BLUE], "CARD UPGRADE": ["CARD UPGRADE", RED], "REMOVE ONE CARD": ["REMOVE ONE CARD", RED], "CHALLENGE": ["CHALLENGE", RED]}


static func kind_color(offer: Dictionary) -> Color:
	var defense: bool = coach_defends(offer.name) if offer.kind == "ASSISTANT" else offer.side == "defense"
	return BLUE if defense else KINDS[offer.kind][1]


static func coach_defends(assistant_name: String) -> bool:
	return Perks.for_defense(Perks.ASSISTANT, assistant_name)


## The same color on a card that isn't the one picked.
static func faded(color: Color) -> Color:
	return color.darkened(0.45).lerp(TILE_GRAY, 0.25)


# -- words -----------------------------------------------------------------------------------


static func _broken(entries: Array, room: float) -> Array:
	var lines := []
	for one in entries:
		for words in break_lines(one[1], one[0], one[2], room):
			lines.append([words, one[1], one[2], one[3]])
	return lines


static func _height(lines: Array, pitch := 0.93) -> float:
	return lines.reduce(func(sum, one): return sum + one[2] * pitch, 0.0)


## How much of a width a picture may take, "most" or less, so that the words beside it fit: with room to spare if it can still be a good size.
static func share(entries: Array, wide: float, tall: float, most: float, by := 1.0) -> float:
	for limits in [[0.82, most * 0.85], [1.0, 0.12]]:
		var part := most
		while part > limits[1]:
			var room := wide * (1 - part) / by
			var lines := _broken(entries, room)
			if _height(lines) <= tall * limits[0] + 4 and lines.all(func(one): return one[0].length() > 1 and Kit.width(one[1], one[0], one[2]) <= room):
				return part
			part -= 0.01
	return 0.12


## Lines one under the other, centered in the area: each entry is [words, font, size, color], broken where it is too wide. "side" as in Kit.text; "by"
## is how far they are squeezed sideways, and "pitch" a line's height for its letters'.
func stack(entries: Array, area: Rect2, side := 0, by := 1.0, pitch := 0.93) -> void:
	var lines := _broken(entries, area.size.x / by)
	var tall := _height(lines, pitch)
	if tall > area.size.y + 5:
		Kit.problems["%s: too much in %s: %s" % [name, area.size, entries.map(func(one): return one[0])]] = true
	var y := area.get_center().y - tall / 2
	var x := area.position.x + area.size.x * (side + 1) / 2.0
	for one in lines:
		var high: float = one[2] * pitch
		draw_set_transform(Vector2(x, y + high / 2), 0, Vector2(by, 1))
		Kit.text(self, one[1], one[0], 0, 0, one[2], one[3], side, area.size.x / by)
		y += high
	draw_set_transform(Vector2.ZERO)


## A trigger's tag, then what it does, going on under the tag when it needs more lines. "side" is -1 or 0. With "most" lines, the words may
## be squeezed a little sideways to keep to them. Returns how many lines it took.
func tagged(when: String, line: String, area: Rect2, side := -1, most := 9, pitch := 21.0, draw := true) -> int:
	var tag := Kit.width(Kit.BOLD, when, 20) + 14
	var by := 1.02
	var lines := []
	while lines.is_empty() or (lines.size() > most and by > 0.74):
		by -= 0.02
		lines = [""]
		for word in line.split(" "):
			var longer: String = (lines[-1] + " " + word).strip_edges()
			if Kit.width(Kit.BOLD, longer, 20) > area.size.x / by - (tag + 8 if lines.size() == 1 else 0.0):
				lines.append(word)
			else:
				lines[-1] = longer
	if not draw:
		return lines.size()
	if area.size.y > 0 and lines.size() * pitch > area.size.y + 4:
		Kit.problems["%s: no room for '%s %s'" % [name, when, line]] = true
	draw_set_transform(area.position, 0, Vector2(by, 1))
	for i in lines.size():
		var y := (i + 0.5) * pitch
		var wide := Kit.width(Kit.BOLD, lines[i], 20) + (0.0 if i else tag + 8)
		var x := (area.size.x / by - wide) * (side + 1) / 2.0
		if i == 0:
			draw_rect(Rect2(x, y - 10, tag, 20), GOLD)
			Kit.text(self, Kit.BOLD, when, x + 7, y, 20, BLACK)
			x += tag + 8
		Kit.text(self, Kit.BOLD, lines[i], x, y, 20, Color.WHITE, -1, area.size.x / by - x)
	draw_set_transform(Vector2.ZERO)
	return lines.size()


## A tagged line in the middle of an area: on one line where a little squeezing is enough, else on two.
func one_or_two(when: String, line: String, area: Rect2) -> void:
	var whole := Kit.width(Kit.BOLD, when, 20) + 22 + Kit.width(Kit.BOLD, line, 20)
	var lines := 1 if whole * 0.86 <= area.size.x else 2
	tagged(when, line, Rect2(area.position.x, area.get_center().y - lines * 11, area.size.x, lines * 22), 0, lines, 22)


## The same in the middle of any area, on as many lines as it has room for. "one" is {when, line}.
func tagged_in(one: Dictionary, area: Rect2, side := -1) -> void:
	if not one.when:
		stack([[one.line, Kit.BOLD, 20, Color.WHITE]], area, side)
		return
	var most := maxi(1, int((area.size.y + 4) / 21))
	var lines := tagged(one.when, one.line, Rect2(area.position, Vector2(area.size.x, 0)), side, most, 21, false)
	tagged(one.when, one.line, Rect2(area.position.x, area.get_center().y - lines * 10.5, area.size.x, minf(area.size.y, lines * 21)), side, most, 21)


## A line's number and the rest of it, so the number can be big: "+4 POWER". Without one, the number is empty.
static func number_first(line: String) -> Array:
	var at := line.find(" ")
	return [line.left(at), line.substr(at + 1)] if line.left(1) in ["+", "-"] else ["", line]


# -- small pieces ----------------------------------------------------------------------------


func section(r: Rect2) -> void:  # a calm back that holds a group together
	poly(slant(Rect2(r.position + Vector2(4, 5), r.size), 8), Color(0, 0, 0, 0.45))
	poly(slant(r, 8), FACE)


## A strip across a panel, from "top" to "bottom" of it, whose ends follow the panel's own slant. "from" and "to" are across it, 0 to 1.
func strip(r: Rect2, top: float, bottom: float, from := 0.0, to := 1.0) -> PackedVector2Array:
	var made := PackedVector2Array()
	for at in [[from, top], [to, top], [to, bottom], [from, bottom]]:
		made.append(Vector2(lerpf(r.position.x + 1, r.end.x, at[0]) + 8 * (1 - at[1] / r.size.y), r.position.y + at[1]))
	return made


func helmet(area: Rect2, color: Color) -> void:
	art("helmet/shell", area, color)
	art("helmet/rest", area)


## Standing on the grass, with its shadow.
func big_helmet(center: Vector2, tall: float, color: Color) -> void:
	draw_set_transform(center + Vector2(0, tall * 0.44), 0, Vector2(1, 0.12))
	draw_circle(Vector2.ZERO, tall * 0.62, Color(0, 0, 0, 0.45))
	draw_set_transform(Vector2.ZERO)
	helmet(Rect2(center - Vector2(tall * 0.65, tall / 2), Vector2(tall * 1.3, tall)), color)


func trophy(middle: Vector2, tall: float) -> void:
	var u := tall / 20.0
	var bar := func(one: Array, grow: float, color: Color): draw_rect(Rect2(middle + Vector2(one[0] - grow, one[1] - grow - 10) * u, Vector2(one[2] + 2 * grow, one[3] + 2 * grow) * u), color)
	for grow in [0.8, 0.0]:
		for one in [[-6, 0, 12, 8], [-5, 8, 10, 2], [-3.5, 10, 7, 1.5], [-1.2, 11, 2.4, 4], [-3, 15, 6, 2], [-5, 17, 10, 3], [-9, 1, 3, 1.5], [6, 1, 3, 1.5], [-9, 1, 1.5, 6], [7.5, 1, 1.5, 6], [-9, 6, 4, 1.5], [5, 6, 4, 1.5]]:
			bar.call(one, grow, BLACK if grow else GOLD)
	for one in [[3, 0, 3, 8, Color("b98a00")], [-4.5, 1, 1.5, 6, Color("fff3a0")], [-5, 17, 10, 1, Color("b98a00")]]:
		bar.call(one, 0, one[4])


## A player's head, hair and all, as large as fits in "area" and standing on its bottom.
static var _tops := {}


func bust(face: String, area: Rect2, most := 0.62) -> void:
	var framed: Rect2 = Faces.FACES[face]
	if not _tops.has(face):  # where his hair and face are in the picture
		var picture: Image = load("res://art/heads/%s.png" % face).get_image()
		if picture.is_compressed():
			picture.decompress()
		_tops[face] = picture.get_region(Rect2i(0, 0, picture.get_width(), int(framed.end.y * 0.86))).get_used_rect()
	var used: Rect2 = _tops[face]
	var neck := area.size.y * 0.13
	var by := minf(minf(area.size.y * most / framed.size.y, (area.size.y - neck - 3) / (framed.end.y - used.position.y)), (area.size.x - 4) / used.size.x)
	var middle := area.get_center().x + (framed.get_center().x - used.get_center().x) * by
	head(face, middle, area.end.y - neck, framed.size.y * by, area.end.y, area)


func arrow(center: Vector2, tall: float, up: bool, color: Color) -> void:
	var way := -1.0 if up else 1.0
	draw_colored_polygon(PackedVector2Array([center + Vector2(0, way * tall / 2), center + Vector2(tall * 0.6, -way * tall / 2), center + Vector2(-tall * 0.6, -way * tall / 2)]), color)


func right_arrow(center: Vector2, tall: float, color := GOLD) -> void:
	draw_colored_polygon(PackedVector2Array([center + Vector2(tall * 0.5, 0), center + Vector2(-tall * 0.4, tall * 0.55), center + Vector2(-tall * 0.4, -tall * 0.55)]), color)


## What something costs. Red on black when you can't pay it.
func price(r: Rect2, words: String, can := true) -> void:
	poly(slant(r, 5), GOLD if can else WELL, BLACK if can else TIRED, 2)
	Kit.text(self, lean, words, r.get_center().x + 2, r.get_center().y, 22, BLACK if can else TIRED, 0, r.size.x)


## A wide button: its words, and maybe a price. "main" is the one gold button; "off" can't be pressed yet. "state" is a page's: 1 with the mouse on
## it, 2 held down.
func wide_button(r: Rect2, words: String, cost := "", main := false, off := false, small := "", state := 0, color := BLUE) -> void:
	color = FACE if off else GOLD if main else color
	r.position += Vector2.ZERO if off else [Vector2.ZERO, Vector2(-2, -3), Vector2(3, 4)][state]
	panel(r, color.lightened(0.18) if state and not off else color)
	var ink := BLACK if main and not off else Color("aeb8c5") if off else Color.WHITE
	var middle := r.get_center() + Vector2(3 - (38 if cost else 0), 0)
	var tall := fit(words, 32 if main else 26, r.size.x - (110 if cost else 26))
	Kit.text(self, lean, words, middle.x, middle.y - (12 if small else 0), tall, ink, 0, r.size.x - 16)
	if small:
		Kit.text(self, Kit.BOLD, small, middle.x, middle.y + 17, 21, ink, 0, r.size.x - 16)
	if cost:
		price(Rect2(r.end.x - 82, r.get_center().y - 17, 70, 34), cost)


## Your eight, two rows: each play's player over the defender who stops that play.
func player_tile(r: Rect2, who: Dictionary, hot := false) -> void:
	var color := side_color(who.side == "defense")
	poly(slant(r, 5), TILE_GRAY, GOLD if hot else Color(1, 1, 1, 0.6), 4 if hot else 2)
	var photo := Rect2(r.position + Vector2(3, 2), Vector2(r.size.x * 0.4, r.size.y - 4))
	draw_colored_polygon(slant(photo, 4), flat(color))
	var face := face_name(who.perk, who.side == "defense")
	bust(face, Rect2(photo.position + Vector2(3, 0), photo.size))
	var x := (photo.end.x + r.end.x) / 2 + 4
	squeeze(Kit.BOLD, who.position, x, r.position.y + r.size.y * 0.3, 20, QUIET, r.end.x - photo.end.x - 5)
	Kit.text(self, lean, str(who.now), x, r.position.y + r.size.y * 0.7, 25, Color.WHITE, 0)


## One stat, with a small arrow up or down when it is better or worse than an average player's.
func stat(r: Rect2, one: Array) -> void:
	poly(cut(r, 8), WELL)
	var y := r.get_center().y
	Kit.text(self, Kit.BOLD, one[0], r.position.x + 14, y, 22, QUIET)
	loud(one[1], r.end.x - 36, y, 27, Color.WHITE, 1, 0)
	if one[2]:
		arrow(Vector2(r.end.x - 19, y), 15, one[2] > 0, BARS if one[2] > 0 else TIRED)


# -- the top row -----------------------------------------------------------------------------


func title(words: String, under: String) -> void:
	loud(words, safe.position.x + 6, safe.position.y + (20 if phone else 24), 44, GOLD, -1, 10)
	loud(under, safe.position.x + 6, safe.position.y + (51 if phone else 57), 21, Color.WHITE, -1, 6, Kit.BOLD)


## The top of a page opened over another: its title, and the gold way back.
func back_row(words: String, under: String, state := 0) -> void:
	title(words, under)
	wide_button(back_rect(), "BACK", "", true, false, "", state)


func back_rect() -> Rect2:
	return Rect2(safe.end.x - 252, safe.position.y, 244, top_tall())


func top_tall() -> float:
	return 58.0 if phone else 66.0


func pause_button(tall: float, state := 0) -> void:
	button({id = "", rect = Rect2(safe.end.x - 112, safe.position.y, 104, tall), words = ["PAUSE"]}, state == 1, state == 2)


## The run as a line of stops: DRAFT in a plate of its own, then every week, then the three playoff rounds, with a gap between each. Green for a
## win and red for a loss, with their letter; gold where you are now, or its color with a gold edge once it is "over". "at" is 0 for the draft,
## then the week; "words" go under a week. While a new week begins, "moving" is {was (where the gold one comes from), part (how far it is, 0 to 1), lit
## (whether the last week shows how it ended)}.
func progress(r: Rect2, at: int, history: Array, weeks: int, words := "", over := false, moving := {}) -> void:
	var plate := 58.0
	var step := (r.size.x - plate) / (weeks + 4)  # the weeks, three rounds, and two gaps of half a stop
	var y := r.position.y + (14.0 if words else r.size.y / 2)
	var x := func(i): return r.position.x + plate + (i + (0.5 if i > weeks else 0.0)) * step
	var end: float = x.call(weeks + 3)
	draw_line(Vector2(r.position.x + plate / 2, y), Vector2(end, y), BLACK, 8)
	draw_line(Vector2(r.position.x + plate / 2, y), Vector2(end, y), Color("8d9aa5"), 3)
	var draft := Rect2(r.position.x + 2, y - 13, plate - 4, 26)
	poly(slant(draft.grow(2), 4), BLACK)
	poly(slant(draft, 4), GOLD if at == 0 else STEEL, GOLD if at == 0 else Color("8d9aa5"), 2)
	Kit.text(self, Kit.BOLD, "DRAFT", draft.get_center().x + 1, y, 20, BLACK if at == 0 else Color.WHITE, 0)
	for i in range(1, weeks + 4):
		var result: String = history[i - 1].result if i <= history.size() else ""
		var now: bool = i == at and not moving
		if moving and not moving.lit and i == history.size():
			result = ""
		var side := minf(step - 5, 28 if now else 23)
		var spot := Rect2(x.call(i) - side / 2, y - side / 2, side, side)
		var color: Color = {"WIN": GOOD, "LOSS": BAD, "BYE": TEAL}.get(result, GOLD if now else WELL)
		poly(slant(spot.grow(2), 3), BLACK)
		poly(slant(spot, 3), color, GOLD if now or i == weeks + 3 else Color("8d9aa5"), 4 if now and result else 2)
		if result:
			Kit.text(self, Kit.HEAVY, result[0], spot.get_center().x + 1, y, 20, Color.WHITE, 0)
		if now and words:
			var wide := Kit.width(Kit.BOLD, words, 21)
			loud(words, clampf(x.call(i), r.position.x + wide / 2, r.end.x - wide / 2), y + 29, 21, GOLD, 0, 6, Kit.BOLD)
	if moving:
		var side := minf(step - 5, 28)
		var spot := Rect2(lerpf(x.call(moving.was) if moving.was else draft.get_center().x, x.call(at), moving.part) - side / 2, y - side / 2, side, side)
		poly(slant(spot.grow(2), 3), BLACK)
		poly(slant(spot, 3), GOLD, GOLD, 2)


## The top row of every screen but the shop: its title, the run so far, and PAUSE.
func top_row(tall: float, words: String, under: String, at: int, season: Dictionary, stop: String, over := false, pause := 0) -> void:
	title(words, under)
	pause_button(tall, pause)
	progress(Rect2(safe.end.x - 112 - 24 - 500, safe.position.y + 6, 500, tall - 6), at, season.get("history", []), season.get("weeks", 10), stop, over)


## "at" is which stop is now: the week, or a playoff round after the last one.
static func stop(season: Dictionary) -> int:
	return season.weeks + season.playoff_round if season.playoff_round else season.week


func season_strip(r: Rect2, season: Dictionary, moving := {}) -> void:
	panel(r)
	var y := r.position.y + r.size.y * 0.27
	var left := r.position.x + 20
	Kit.text(self, Kit.BOLD, "WINS", left, y, 21, QUIET)
	Kit.text(self, lean, str(season.record[0]), left + 48, y, 24, BARS)
	Kit.text(self, Kit.BOLD, "LOSSES", left + 96, y, 21, QUIET)
	Kit.text(self, lean, str(season.record[1]), left + 164, y, 24, TIRED)
	var flipped: bool = moving and moving.part < 0.5
	var words: String = "NEW SEASON" if flipped and season.week == 1 else season.round_name if season.playoff_round else "WEEK %d" % (season.week - int(flipped))
	Kit.text(self, lean, words, r.end.x - 14, y, 22, GOLD, 1)
	progress(Rect2(r.position.x + 10, r.position.y + r.size.y * 0.5, r.size.x - 14, r.size.y * 0.42), stop(season), season.history, season.weeks, "", false, moving)


## While they come in, "slide" is how far their helmet still has to go, and "letters" how many of their name's show.
func rival_box(r: Rect2, rival: Dictionary, slide := 0.0, letters := 99) -> void:
	panel(r)
	if slide < r.size.x - 90:
		helmet(Rect2(r.position + Vector2(12 + slide, 5), Vector2(74, r.size.y - 10)), Color(rival.color))
	if not letters:
		return
	var left := r.position.x + 98
	var next := Kit.text(self, Kit.BOLD, "NEXT", left, r.position.y + r.size.y * 0.3, 21, QUIET)
	var room := r.end.x - left - next - 16
	loud(rival.name.left(letters), left + next + 8, r.position.y + r.size.y * 0.3, fit(rival.name, 26, room), Color.WHITE, -1, 0)
	var x := left - 2
	for label in rival.labels:  # their offense, then their defense
		var wide := Kit.width(Kit.BOLD, label[0], 20) + 14
		poly(slant(Rect2(x, r.position.y + r.size.y * 0.54, wide, 23), 4), side_color(label == rival.labels[1]))
		Kit.text(self, Kit.BOLD, label[0], x + wide / 2 + 2, r.position.y + r.size.y * 0.54 + 11.5, 20, Color.WHITE, 0)
		x += wide + 7


# -- what the shop sells ---------------------------------------------------------------------


## A card from the deck, seen small: a play's symbol, or "mark" on a plain one.
func small_card(center: Vector2, tall: float, color: Color, turn := 0.0) -> void:
	draw_set_transform(center, turn)
	var r := Rect2(Vector2(-0.36, -0.5) * tall, Vector2(0.72, 1) * tall)
	poly(cut(Rect2(r.position + Vector2(3, 4), r.size), 7), BLACK)
	poly(cut(r, 7), color, Color.WHITE, 3)
	draw_set_transform(Vector2.ZERO)


## What a small card says under its play: [words, font, size, color] each, and how tall that is when it is this wide.
const DECK_BY := 0.82  # how far its words are squeezed sideways


func _deck_words(one: Dictionary, wide: float) -> Array:
	var words := [[one.line, Kit.BOLD, 20, BLACK]] if one.effect else []
	if one.upgrade:
		words.append([one.upgrade, Kit.BOLD, 20, Color("0a4f1c") if words else BARS])
	return _broken(words, (wide - 14) / DECK_BY)


func deck_foot(one: Dictionary, wide: float) -> float:
	return maxf(66, _height(_deck_words(one, wide), 0.88) + (32 if one.effect else 12))


## One kind of card in your deck, as a small match card: "one" is a playbook's {effect, line, upgrade, count, left, why}. "picked" is gold all round, "why" says
## what stops it from being picked, and one with none left to draw is dark.
func deck_card(r: Rect2, family: int, face: String, one: Dictionary, picked := false, hot := false) -> void:
	var off: bool = one.left == 0 or one.why
	if hot:
		r.position -= Vector2(1, 3)
	if picked:
		poly(slant(r.grow(6), 8), GOLD)
	panel(r, GOLD if picked else FACE, picked)
	var foot := deck_foot(one, r.size.x)
	var photo := r.size.y - foot
	draw_colored_polygon(strip(r, 2, photo), flat(RED))
	bust(face, Rect2(r.position + Vector2(10, 6), Vector2(r.size.x - 12, photo - 20)), 0.54)
	Kit.symbol(self, family, r.position + Vector2(24, 21), 25, Color.WHITE, RED.darkened(0.5))
	if one.effect:
		draw_colored_polygon(strip(r, photo, r.size.y - 2, 0.015, 0.985), GOLD)
	name_band(r, photo - 25, 29, "", GOLD if picked else RED, 21, 2)
	var name_ := "PICKED" if picked else Rules.NAMES[family] as String
	draw_set_transform(Vector2(r.get_center().x + 2, r.position.y + photo - 10.5), 0, Vector2(minf(1, (r.size.x - 26) / Kit.width(lean, name_, 21)), 1))
	loud(name_, 0, 0, 21, BLACK if picked else Color.WHITE, 0, 0 if picked else 7)
	draw_set_transform(Vector2.ZERO)
	var words := Rect2(r.position.x + 7, r.end.y - foot + 6, r.size.x - 14, foot - 10)
	if one.effect:
		squeeze(lean, one.effect, r.get_center().x, words.position.y + 10, 21, BLACK, words.size.x - 4)
		words = words.grow_individual(0, -20, 0, 0)
	var lines := _deck_words(one, r.size.x)
	if lines:
		stack(lines.map(func(line): return [line[0], line[1], line[2], Color("0a4f1c") if picked and not one.effect else line[3]]), words, 0, DECK_BY, 0.88)
	if off:
		poly(slant(r, 8), Color(0.04, 0.05, 0.06, 0.62))
	var says := "%d LEFT" % one.left if one.left >= 0 else "X%d" % one.count as String
	var plate := Rect2(r.end.x - Kit.width(lean, says, 22) - 18, r.position.y + 5, Kit.width(lean, says, 22) + 20, 27)
	poly(slant(plate, 5), BLACK)
	Kit.text(self, lean, says, plate.get_center().x + 2, plate.get_center().y, 22, Color("8d97a0") if off else GOLD, 0)
	if one.why:
		var note := Rect2(r.position.x + 3, r.position.y + photo - 82, r.size.x, 52)
		poly(slant(note, 4), FLAG, Color.WHITE, 2)
		stack([[one.why, Kit.BOLD, 20, Color.WHITE]], note.grow(-4), 0, DECK_BY, 0.95)


## The picture of an offer, over one flat color that fills "shape"; the picture itself stands in "area". "face" is your player there now.
func offer_art(offer: Dictionary, shape: PackedVector2Array, area: Rect2, face: String) -> void:
	var color := kind_color(offer)
	draw_colored_polygon(shape, flat(color))
	var middle := area.get_center()
	var tall := minf(area.size.y, area.size.x * 1.15)
	match offer.kind:
		"UPGRADE", "TRANSFER":
			bust(face, area)
		"ASSISTANT": art("assistants/" + offer.name.to_lower().replace(" ", "_").replace("-", "_"), area.grow(-3))
		"BYE WEEK": art("assistants/bye_week", area.grow(-3))
		"NEW PLAY":
			small_card(middle, tall * 0.9, color, 0.08)
			Kit.symbol(self, offer.family, middle, tall * 0.48, Color.WHITE, color.darkened(0.5))
		"SCHEME": Kit.shield(self, offer.family, middle, tall * 0.88, BLUE, Color.WHITE)
		"CARD UPGRADE":
			small_card(middle, tall * 0.9, INK, 0.08)
			loud("+1", middle.x, middle.y, maxi(20, int(tall * 0.4)), GOLD, 0, 0)
		"REMOVE ONE CARD":
			small_card(middle, tall * 0.9, INK, -0.08)
			for edge in [5.0, 0.0]:
				for way in [-1, 1]:
					var reach := Vector2(tall * 0.27, tall * 0.27 * way)
					draw_line(middle - reach, middle + reach, BLACK if edge else TIRED, tall * 0.11 + edge)
		"CHALLENGE":  # the coach's red flag
			var flag := func(by: float, points: Array): return PackedVector2Array(points.map(func(at): return middle + Vector2(at[0], at[1]) * by))
			if area.size.x < 50:  # little room beside the words: upright on a pole
				var wide := minf(area.size.x * 0.88, area.size.y / 1.8)
				middle.x += 2
				for edge in [6.0, 0.0]:
					draw_line(middle + Vector2(-0.36 * wide, -0.78 * wide - edge / 2), middle + Vector2(-0.36 * wide, 0.86 * wide + edge / 2), BLACK if edge else Color.WHITE, 5 + edge)
				poly(flag.call(wide, [[-0.3, -0.74], [-0.08, -0.82], [0.16, -0.68], [0.44, -0.76], [0.44, -0.08], [0.16, 0.0], [-0.08, -0.14], [-0.3, -0.06]]), Color("ff3b30"), BLACK, 3)
				return
			tall *= 0.85
			poly(flag.call(tall, [[-0.4, -0.28], [-0.12, -0.38], [0.14, -0.24], [0.42, -0.34], [0.36, 0.12], [0.1, 0.24], [-0.14, 0.1], [-0.36, 0.2]]), Color("ff3b30"), BLACK, 4)
			draw_circle(middle + Vector2(-0.36, 0.3) * tall, tall * 0.1, BLACK)
			draw_circle(middle + Vector2(-0.36, 0.3) * tall, tall * 0.07, Color("ffb52e"))


## Over an offer you can't have now: dim. Its price goes on top of this. One you bought stays to be seen through the dark, under a gray stamp.
func offer_state(r: Rect2, offer: Dictionary) -> void:
	if offer.bought:
		poly(slant(r, 8), Color(0.04, 0.05, 0.06, 0.66))
		draw_set_transform(r.get_center() + Vector2(4, 0), -0.2)
		poly(cut(Rect2(-72, -23, 144, 46), 6), Color(0.04, 0.05, 0.06, 0.6), STAMP, 4)
		loud("BOUGHT", 0, 0, 28, STAMP, 0, 0)
		draw_set_transform(Vector2.ZERO)
	elif offer.why:
		poly(slant(r, 8), Color(0.05, 0.07, 0.08, 0.5))


## Faint, so the offers stand out. "can": you have the AP and it is next.
func locked_slot(r: Rect2, number: int, cost: int, can: bool) -> void:
	poly(slant(r, 8), Color(WELL, 0.55), Color(1, 1, 1, 0.14), 2)
	var ink := Color("a3adb6") if can else Color("7d8790")
	var middle := r.get_center() + Vector2(4, 0)
	draw_arc(middle - Vector2(0, 38), 8, PI, TAU, 12, ink, 3)
	draw_rect(Rect2(middle.x - 11, middle.y - 38, 22, 16), ink)
	Kit.text(self, lean, "SLOT %d" % number, middle.x, middle.y - 3, 23, ink, 0)
	Kit.text(self, lean, "%d AP" % cost, middle.x, middle.y + 27, 23, GOLD.darkened(0.12) if can else ink, 0)


# -- people ----------------------------------------------------------------------------------


## A head coach whole, over one flat gray: a lighter one once he is picked.
func coach_photo(shape: PackedVector2Array, area: Rect2, coach: String, on: bool) -> void:
	draw_colored_polygon(shape, LIT if on else TILE_GRAY)
	art(coach_art(coach), area)


static func coach_art(coach: String) -> String:
	return "coaches/" + COACHES.get(coach, coach.to_lower().replace(" ", "_"))


## Only his head and shoulders.
func coach_head(area: Rect2, coach: String) -> void:
	draw_rect(area, LIT)
	art(coach_art(coach), Rect2(0, 0, 0, 0))  # loads it
	var picture: Texture2D = _heads[coach_art(coach)]
	var used: Rect2 = picture.get_image().get_used_rect()
	var tall := used.size.y * 0.3
	var wide := tall * area.size.x / area.size.y
	var middle := picture.get_image().get_region(Rect2i(0, int(used.position.y), picture.get_width(), int(used.size.y * 0.14))).get_used_rect().get_center().x
	draw_texture_rect_region(picture, area, Rect2(middle - wide / 2, used.position.y - tall * 0.05, wide, tall))


func hired_chip(r: Rect2) -> void:
	poly(slant(r, 5), GOLD, BLACK, 2)
	Kit.text(self, lean, "HIRED", r.get_center().x + 2, r.get_center().y, 22, BLACK, 0, r.size.x)


## A player to draft, big: his face behind his name's band, in his play's color.
func big_player(r: Rect2, tall: float, who: Dictionary, view: Dictionary, lit: bool) -> void:
	var color := side_color(view.side == "defense")
	draw_colored_polygon(strip(r, 2, tall), color.darkened(0.08) if lit else faded(color))
	bust(face_name(who.perk, view.side == "defense"), Rect2(r.position + Vector2(8, 6), Vector2(r.size.x - 10, tall - 6)), 0.68)
	if view.side == "defense":
		Kit.shield(self, view.family, r.position + Vector2(38, 34), 50, color, Color.WHITE)
	else:
		Kit.symbol(self, view.family, r.position + Vector2(36, 32), 36, Color.WHITE, color.darkened(0.5))


## A name on a slanted band across a panel, a little past its sides ("out"). One too long for it even at the smallest size is squeezed sideways.
func name_band(r: Rect2, top: float, tall: float, words: String, color: Color, most := 30, out := 4.0) -> void:
	var band := Rect2(r.position.x - out, r.position.y + top, r.size.x + 2 * out, tall)
	poly(slant(band, 10), BLACK)
	poly(slant(band.grow(-4), 9), color)
	var size := fit(words, most, r.size.x - 18)
	var wide := Kit.width(lean, words, size)
	var by := 1.0
	var middle := band.get_center() + Vector2(4, 0)
	if wide > r.size.x - 18:
		by = maxf((r.size.x - 30) / wide, 0.7)
		draw_set_transform(middle, 0, Vector2(by, 1))
		middle = Vector2.ZERO
	loud(words, middle.x, middle.y, size, Color.WHITE, 0, 9, lean, (r.size.x - 18) / by)
	draw_set_transform(Vector2.ZERO)


func open_spot(r: Rect2) -> void:  # room for another assistant coach
	poly(cut(r, 8), Color(WELL, 0.55), Color(1, 1, 1, 0.14), 2)
	Kit.text(self, Kit.BOLD, "OPEN SPOT", r.get_center().x, r.get_center().y, 21, Color("8d97a0"), 0)


## A position still without a player: the one being picked in gold.
func empty_position(r: Rect2, position_name: String, now: bool) -> void:
	poly(slant(r, 5), GOLD if now else Color(WELL, 0.8), Color.WHITE if now else Color(1, 1, 1, 0.2), 2)
	Kit.text(self, Kit.BOLD, position_name, r.get_center().x + 3, r.get_center().y, 22, BLACK if now else Color("aeb8c5"), 0, r.size.x)
