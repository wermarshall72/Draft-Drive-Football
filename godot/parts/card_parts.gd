extends "res://parts/parts.gd"
## Cards, the deck, and the discard pile. Like every part, they are given what to show and know no rules; what is a play and what is a special card
## is said in rules/perks.gd.

const FLAG_RED := Color("ff3b30")
const DIM_WORDS := Color("c3cad3")
const PILE_CARD := 76.0  # how wide a card on a pile is
const SHEET := Color("c9d2dc")
const SHEET_2 := Color("8b96a3")
const PHOTO := 103.0  # how tall the picture on a card is
const ROW := 6  # the opened discard pile: cards in a row, while they have room for all their words
const FULL_LIST := 2 * ROW


static func _broken(entries: Array, room: float) -> Array:
	var lines := []
	for one in entries:
		for words in break_lines(one[1], one[0], one[2], room):
			lines.append([words, one[1], one[2], one[3]])
	return lines


static func _height(lines: Array, pitch := 0.93) -> float:
	return lines.reduce(func(sum, one): return sum + one[2] * pitch, 0.0)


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


func helmet(area: Rect2, color: Color) -> void:
	art("helmet/shell", area, color)
	art("helmet/rest", area)


# -- cards in the hand (drawn from this layer's own corner, so the layer can move and tilt) ---


## The picture, his position, and the name band, for a picture this tall. Returns where the band ends.
func _top(name_: String, defense: bool, position_name: String, face: String, photo_tall: float, band_tall: float, power := "", tired := false) -> Rect2:
	var photo := Rect2(3, 3, size.x - 6, photo_tall)
	var band := Rect2(-3, photo.end.y - band_tall + 4, size.x + 2, band_tall)
	if face:
		backing(photo, side_color(defense))
		head(face, size.x / 2 - (8 if power else 4), band.position.y - 2, photo_tall * 0.64, photo.end.y - 4, Rect2(0, -60, size.x, 400))
		var wide := 56.0 if position_name.length() < 6 else 62.0
		_plate(Rect2(size.x - wide - 2, photo.position.y + 4, wide, 46 if power else 25), position_name, power, tired)
	_band(name_, band, side_color(defense))
	return band


func _band(name_: String, band: Rect2, color: Color) -> void:
	poly(slant(band, 9), BLACK)
	poly(slant(band.grow_individual(-4, -4, -4, -4), 8), color)
	tight(lean, name_, size.x / 2 + 2, band.get_center().y, 27, Color.WHITE, size.x - 20, 0, 9)


## STAMINA, what a play takes when picked, then the four bars as wide as the card: there is no room beside the word.
func _stamina(left: int, uses: int, hot: bool, y: float, after := "") -> void:
	Kit.text(self, Kit.BOLD, "STAMINA", 10, y, 20, QUIET)
	if hot:
		tight(Kit.HEAVY if not after else Kit.BOLD, takes(uses) + after, size.x - 9, y, 20, Color.WHITE, size.x - 28 - Kit.width(Kit.BOLD, "STAMINA", 20), 1)
	stamina_bars(11, size.x - 11, y + 15.5, left, left - uses if hot else left, 11)


## One play. "look" can hold: hot, low and high (the window as it slides), landed (yards: where the ball came down in it).
func play_card(card: Dictionary, look := {}) -> void:
	var play: Dictionary = Rules.PLAYS[card.family]
	var hot: bool = look.get("hot", false)
	var middle := size.x / 2
	panel(Rect2(Vector2.ZERO, size), FACE, hot)
	var band := _top(Rules.NAMES[card.family], false, Rules.LEADS[card.family], face_name(card.perk, false), PHOTO, 36)
	Kit.symbol(self, card.family, Vector2(23, 21), 30, BLACK, BLACK, BLACK)
	Kit.symbol(self, card.family, Vector2(21, 19), 27, Color.WHITE, RED.darkened(0.5))
	if card.get("upgraded", 0):
		draw_rect(Rect2(38, 7, 28, 20), BLACK)
		Kit.text(self, Kit.HEAVY, "%+d" % card.upgraded, 52, 17, 20, GOLD, 0)
	for good in 2:
		var scheme: int = Rules.OPPOSITES[card.family] if good == 1 else card.family
		var tile := Rect2(6 if good == 1 else size.x - 37, band.position.y - 33, 31, 32)
		poly(cut(tile.grow(2), 8), BLACK)
		poly(cut(tile, 7), Color("1fae54") if good == 1 else Color("e02a26"), Color.WHITE, 2)
		Kit.shield(self, scheme, tile.get_center(), 27, BLUE, Color.WHITE)
	var y := band.end.y
	# the window
	var tall := 39
	var words := "%d TO %d" % [card.low, card.high]
	var yards := Kit.width(Kit.BOLD, "YARDS", 20)
	var room := size.x - 20 - yards - 7
	while tall > 28 and Kit.width(lean, words, tall) * 0.76 > room:  # smaller before it gets too thin
		tall -= 1
	var wide := minf(Kit.width(lean, words, tall), room)
	var left := middle - (wide + 7 + yards) / 2
	tight(lean, words, left, y + 17, tall, GOLD, room, -1, 9)
	Kit.text(self, Kit.BOLD, "YARDS", left + wide + 7, y + 10 + tall * 0.35, 20, QUIET)
	var ends := [str(play.low), str(card.range_high)]
	var bar := Rect2(34, y + 38, size.x - 68, 12)
	draw_rect(bar.grow(3), BLACK)
	draw_rect(bar, BAR)
	var step: float = bar.size.x / (card.range_high - play.low + 1)
	var low: float = look.get("low", card.low)
	var window := Rect2(bar.position.x + (low - play.low) * step, bar.position.y - 4, (look.get("high", card.high) - low + 1) * step, 20)
	draw_rect(window.grow(3), BLACK)
	draw_rect(window, GOLD)
	Kit.text(self, Kit.BOLD, ends[0], bar.position.x - 8, bar.get_center().y, 20, QUIET, 1)
	Kit.text(self, Kit.BOLD, ends[1], bar.end.x + 8, bar.get_center().y, 20, QUIET)
	if look.has("landed"):
		Kit.football(self, Vector2(bar.position.x + (look.landed - play.low + 0.5) * step, bar.get_center().y), 36, -0.3)
	var facts := [["POWER", str(card.power), TIRED if card.power < card.full_power else Color.WHITE], ["BIG PLAY", "%d%%" % card.big_play, BARS]]
	var wides := facts.map(func(one): return Kit.width(Kit.BOLD, one[0], 20) + Kit.width(Kit.HEAVY, one[1], 23) + 14)
	var share_: float = (size.x - 17) / (wides[0] + wides[1])
	var at := 6.0
	for i in 2:
		var tile := Rect2(at, y + 62, wides[i] * share_, 27)
		poly(cut(tile, 6), BLACK)
		var by := minf(1, share_)
		tight(Kit.BOLD, facts[i][0], tile.position.x + 4, tile.get_center().y, 20, QUIET, Kit.width(Kit.BOLD, facts[i][0], 20) * by)
		tight(Kit.HEAVY, facts[i][1], tile.end.x - 4, tile.get_center().y, 23, facts[i][2], Kit.width(Kit.HEAVY, facts[i][1], 23) * by, 1)
		at = tile.end.x + 5
	y += 102
	_stamina(card.stamina, card.uses, hot, y)
	var rows := [["TURNOVER", card.turnover]] + ([["INCOMPLETION", card.miss]] if card.miss else [])
	for i in rows.size():
		var line_y := y + 32 + i * 17.5
		Kit.text(self, Kit.BOLD, rows[i][0], 10, line_y, 20, QUIET)
		Kit.text(self, Kit.HEAVY, "%d%%" % rows[i][1], size.x - 9, line_y, 20, Color.WHITE, 1)
	if card.effect:
		var line := Perks.line(Perks.CARD, card.effect, card.family)
		var lines := [line] if Kit.width(Kit.BOLD, line, 20) * 0.755 <= size.x - 12 else break_lines(Kit.BOLD, line, 20, size.x - 12)
		var high := 41.0 if lines.size() == 1 else 53.0
		var foot := Rect2(3, size.y - high - 3, size.x - 6, high)
		draw_colored_polygon(PackedVector2Array([foot.position + Vector2(1, 0), Vector2(foot.end.x + 2, foot.position.y), foot.end, Vector2(foot.position.x, foot.end.y)]), GOLD if card.effect_on else GRAY)
		var ink := BLACK if card.effect_on else Color.WHITE
		Kit.text(self, lean, card.effect, middle, foot.position.y + (12 if lines.size() == 1 else 9.5), 20, ink, 0)
		for i in lines.size():
			tight(Kit.BOLD, lines[i], middle, foot.position.y + (30 if lines.size() == 1 else 27) + i * 16, 20, ink, size.x - 12, 0)


## One scheme: what it stops, what beats it, and how tired the defender is who would lead it. Picked, its matrix takes the picture's place.
func scheme_card(scheme: Dictionary, hot := false) -> void:
	var family: int = scheme.family
	var middle := size.x / 2
	panel(Rect2(Vector2.ZERO, size), FACE, hot)
	if hot:
		var cell := Vector2((size.x - 15) / 2, 41.0)
		for play in 4:
			var rating: String = {"GOOD": "BAD", "BAD": "GOOD", "OK": "OK"}[Rules.play_rating(play, family)]
			var spot := Rect2(Vector2(8 + (play % 2) * (cell.x + 2), 3 + (play / 2) * (cell.y + 1)), cell)
			poly(cut(spot, 7), RATINGS[rating])
			Kit.symbol(self, play, spot.position + Vector2(15, 11), 18, Color.WHITE, BLACK)
			tight(lean, rating, spot.position.x + 28, spot.position.y + 11, 20, Color.WHITE, cell.x - 31)
			tight(Kit.MEDIUM, Rules.NAMES[play], spot.get_center().x, spot.end.y - 9.5, 20, Color.WHITE, cell.x - 4, 0)
	var band := _top(Rules.NAMES[family] + " D", true, Rules.DEFENDERS[family], "" if hot else face_name(scheme.perk, true), 117, 36, str(scheme.power), scheme.power < scheme.full_power)
	if not hot:
		Kit.shield(self, family, Vector2(27, 29), 40, BLUE, Color.WHITE)
	var y := band.end.y + 4
	for good in 2:
		var row := Rect2(7, y + good * 33, size.x - 14, 30)
		poly(cut(row, 7), GOOD if good == 0 else BAD)
		var word: String = ["STOPS", "BEATEN BY"][good]
		var name_: String = Rules.NAMES[family if good == 0 else Rules.OPPOSITES[family]]
		var by := minf(1, (row.size.x - 20) / (Kit.width(Kit.BOLD, word, 20) + Kit.width(Kit.HEAVY, name_, 20)))
		tight(Kit.BOLD, word, row.position.x + 7, row.get_center().y, 20, Color.WHITE, Kit.width(Kit.BOLD, word, 20) * by)
		tight(Kit.HEAVY, name_, row.end.x - 6, row.get_center().y, 20, Color.WHITE, Kit.width(Kit.HEAVY, name_, 20) * by, 1)
	y += 79
	_stamina(scheme.stamina, scheme.uses, hot, y, " A PLAY")
	var more: int = scheme.stops - Rules.SCHEME_STOP - scheme.perk_stops  # his perk's own line says what it adds
	if more > 0:
		tight(Kit.BOLD, Perks.stops_more(more), middle, y + 32, 20, GOLD, size.x - 14, 0)
	var top := y + 42
	draw_rect(Rect2(10, top, size.x - 18, 2), GRAY)
	var when := Perks.when(Perks.PERK, scheme.perk)
	tight(lean, scheme.perk, middle, top + 13, 21, Color.WHITE, size.x - 14, 0)
	var tag := minf(Kit.width(Kit.BOLD, when, 20) + 12, size.x - 12)
	draw_rect(Rect2(middle - tag / 2, top + 24, tag, 19), GOLD if scheme.perk_on else GRAY)
	tight(Kit.BOLD, when, middle, top + 33.5, 20, BLACK if scheme.perk_on else Color.WHITE, tag - 8, 0)
	var line := Perks.line(Perks.PERK, scheme.perk, 0, scheme.perk_chance)
	var lines := [line] if Kit.width(Kit.BOLD, line, 20) * 0.85 <= size.x - 12 else _two_lines(line)
	for i in lines.size():
		tight(Kit.BOLD, lines[i], middle, top + (54 if lines.size() == 1 else 52) + i * 16.5, 20, Color.WHITE, size.x - 12, 0)


## Broken so that a number stays with what it counts: "THEIR PLAYER", "-40 STAMINA".
func _two_lines(line: String) -> Array:
	var lines := break_lines(Kit.BOLD, line, 20, size.x - 12)
	var last: String = lines[0].get_slice(" ", lines[0].get_slice_count(" ") - 1)
	if lines.size() > 1 and last.left(1) in ["+", "-"]:
		lines[0] = lines[0].trim_suffix(" " + last)
		lines[1] = last + " " + lines[1]
	return lines


## A special card, in the same frame as a play: {effect, can}. It is lit while it can be played.
func special_card(card: Dictionary, hot := false) -> void:
	var lit: bool = card.can
	if lit:
		for i in 4:
			poly(slant(Rect2(Vector2.ZERO, size).grow(13 - i * 3), 8), Color(GOLD, 0.13))
	panel(Rect2(Vector2.ZERO, size), FACE if lit else WELL, lit or hot)
	var photo := Rect2(3, 3, size.x - 6, PHOTO)
	draw_colored_polygon(PackedVector2Array([photo.position + Vector2(8, 2), Vector2(photo.end.x + 7, photo.position.y + 2), Vector2(photo.end.x + 3, photo.end.y), Vector2(photo.position.x + 4, photo.end.y)]), GOLD if lit else Color("3c444c"))
	special_mark(card.effect, Vector2(size.x / 2 + 2, photo.position.y + 29), 74, not lit)
	_band(card.effect, Rect2(-3, photo.end.y - 32, size.x + 2, 36), RED if lit else GRAY)
	var body := Rect2(8, photo.end.y + 8, size.x - 16, size.y - photo.end.y - 14)
	stack([[Perks.line(Perks.SPECIAL, card.effect), Kit.BOLD, 33, Color.WHITE if lit else DIM_WORDS]], body, 0, 0.92, 1.0)


## Its longer description, over its card, clear of the ball. "last" is what it would undo.
func special_box(card: Dictionary, over: Rect2, last: String, ball_at: float) -> void:
	var wide := 384.0
	var tall := 148.0
	var area := Rect2(clampf(over.get_center().x - wide / 2, safe.position.x + 4, safe.end.x - 8 - wide), over.position.y - 24 - tall, wide, tall)
	if over.position.y < bottom_rect().position.y:  # it stands in the end zone
		area.position = Vector2(over.position.x - wide - 24, field_rect().get_center().y - tall / 2)
	elif area.position.x < ball_at + 40 and area.end.x > ball_at - 40:
		area.position.x = ball_at + 40 if area.get_center().x > ball_at else ball_at - 46 - wide
		area.position.x = clampf(area.position.x, safe.position.x + 4, safe.end.x - 8 - wide)
	panel(area, FACE, true)
	var middle := area.get_center().x + 3
	loud(card.effect, middle, area.position.y + 20, 27, Color.WHITE, 0, 0)
	var lines := break_lines(Kit.BOLD, Perks.line(Perks.SPECIAL, card.effect), 22, 230)
	for i in lines.size():
		Kit.text(self, Kit.BOLD, lines[i], middle, area.position.y + 48 + i * 21, 22, Color.WHITE, 0, wide - 20)
	draw_rect(Rect2(middle - 66, area.position.y + 83, 132, 25), GOLD if card.can else GRAY)
	Kit.text(self, Kit.BOLD, Perks.when(Perks.SPECIAL, card.effect), middle, area.position.y + 95.5, 22, BLACK if card.can else Color.WHITE, 0, 128)
	tight(Kit.BOLD, last, middle, area.position.y + 127, 21, QUIET, wide - 24, 0)


## The picture of a special card.
func special_mark(effect: String, middle: Vector2, tall: float, dull := false) -> void:
	match effect:
		"CHALLENGE": _flag(middle, tall, dull)


## The coach's red flag.
func _flag(middle: Vector2, tall: float, dull := false) -> void:
	var red := FLAG_RED.darkened(0.35).lerp(GRAY, 0.25) if dull else FLAG_RED
	var points := PackedVector2Array([[-0.4, -0.28], [-0.12, -0.38], [0.14, -0.24], [0.42, -0.34], [0.36, 0.12], [0.1, 0.24], [-0.14, 0.1], [-0.36, 0.2]].map(func(at): return middle + Vector2(at[0], at[1]) * tall * 1.25))
	poly(points, red, BLACK, 4)
	for ring in [[0.12, BLACK], [0.085, Color("ffb52e").darkened(0.35 if dull else 0.0)]]:
		draw_circle(middle + Vector2(-0.36, 0.3) * tall * 1.25, tall * ring[0], ring[1])


# -- the deck and the discard pile -----------------------------------------------------------


func dashed(r: Rect2, color: Color, width := 3.0) -> void:
	var corners := [r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)]
	for i in 4:
		draw_dashed_line(corners[i], corners[(i + 1) % 4], color, width, 9)


func card_back(r: Rect2, color: Color) -> void:
	poly(cut(r, 7), color.darkened(0.55), Color.WHITE, 3)
	poly(cut(r.grow(-7), 5), color.darkened(0.68), color.lightened(0.15), 2)
	var wide := r.size.x - 12
	helmet(Rect2(r.get_center() - Vector2(wide, wide) / 2, Vector2(wide, wide)), color.lightened(0.12))


## Your deck, thinner as cards leave it. Nothing round it: it can't be pressed. "shuffled": the discard pile has just gone back into it.
func deck(left: int, color: Color, shuffled := false) -> void:
	var area := deck_rect()
	var spot := pile_card(area)
	var sheets := clampi(ceili(left / 2.0), 0, 6)
	if left:
		for i in range(sheets, 0, -1):
			var under := Rect2(spot.position + Vector2(i * 2.5, i * 2.5), spot.size)
			poly(cut(under.grow(1), 7), BLACK)
			poly(cut(under, 7), SHEET if i % 2 else SHEET_2)
		card_back(spot, color)
	else:
		dashed(spot, Color(1, 1, 1, 0.6))
	_pile_words("DECK", left, area, spot)
	if shuffled:
		var tag := Rect2(area.position.x + 2, area.position.y, area.size.x - 6, 30)  # the number stays clear
		poly(slant(tag, 6), GOLD, BLACK, 3)
		Kit.text(self, lean, "SHUFFLED", tag.get_center().x + 3, tag.get_center().y, 21, BLACK, 0, tag.size.x - 8)


## Your discard pile, on a plate like every button: the last card face up, or a dashed outline.
func discard(cards: Array, hot := false) -> void:
	var area := discard_rect()
	panel(area, BLUE.lightened(0.18) if hot else BLUE, hot)
	var spot := pile_card(area)
	if cards:
		for i in range(mini(ceili((cards.size() - 1) / 3.0), 3), 0, -1):
			poly(cut(Rect2(spot.position + Vector2(i * 2.5, i * 2.5), spot.size), 7), SHEET if i % 2 else SHEET_2, BLACK, 1)
		face_up(spot, cards[-1])
	else:
		poly(cut(spot, 7), Color(0, 0, 0, 0.22))
		dashed(spot.grow(-2), Color.WHITE)
	_pile_words("DISCARD", cards.size(), area, spot)


## Where the card on a pile lies.
func pile_card(area: Rect2) -> Rect2:
	return Rect2(area.position.x + 7, area.position.y + 6, PILE_CARD, area.size.y - 18)


func _pile_words(words: String, count: int, area: Rect2, spot: Rect2) -> void:
	var middle := (spot.end.x + 9 + area.end.x) / 2
	squeeze(Kit.BOLD, words, middle, area.position.y + 20, 20, Color.WHITE, area.end.x - spot.end.x - 10)
	loud(str(count), middle, area.get_center().y + 12, 50 if count < 10 else 40, Color.WHITE, 0, 10)


## A card seen small, as on the discard pile: {family, effect, upgrades, used, face (his picture)}. On the shop's offers too. With "words", what it does is under it. "lit": a special
## card that can be played.
func face_up(r: Rect2, card: Dictionary, words := false, lit := false) -> void:
	var special := not Perks.is_play(card)
	poly(cut(r.grow(2), 7), BLACK)
	poly(cut(r, 7), FACE, Color.WHITE, 3)
	var named: PackedStringArray = [card.effect] if special else Rules.NAMES[card.family].split(" ")
	var short: bool = not words and not special
	var band_tall := 38.0 if short else 30.0
	var effect: String = "" if special else card.effect
	var foot := 0.0
	var lines := []
	if words:
		if special:
			lines = break_lines(Kit.BOLD, Perks.line(Perks.SPECIAL, card.effect), 20, (r.size.x - 14) / 0.85)
		elif effect:
			var line := Perks.line(Perks.CARD, effect, card.family)
			lines = [line] if Kit.width(Kit.BOLD, line, 20) * 0.75 <= r.size.x - 12 else break_lines(Kit.BOLD, line, 20, (r.size.x - 14) / 0.85)
		foot = 88
	elif effect:
		foot = 22
	var under := 2.0 if not short else 16.0 if r.size.y > 90 else 5.0  # below the band. A low card keeps the room for his picture
	var photo := Rect2(r.position + Vector2(2, 2), Vector2(r.size.x - 4, r.size.y - foot - band_tall / 2 - under))
	var used: bool = card.get("used", false)
	draw_rect(photo, GOLD if lit else Color("3c444c") if special else flat(RED))
	if special:
		special_mark(card.effect, Vector2(photo.get_center().x, photo.position.y + (photo.size.y - band_tall / 2) / 2), minf(photo.size.y - 24, photo.size.x * 0.8), used)
	else:
		var tall := minf(photo.size.y * 0.58, photo.size.x * 0.62)
		head(card.face, r.get_center().x + (4 if r.size.x > 80 else 11), photo.end.y - band_tall / 2 - 4, tall, photo.end.y, photo.grow(-1))
		Kit.symbol(self, card.family, r.position + (Vector2(17, 17) if r.size.x > 80 else Vector2(14, 14)), 22 if r.size.x > 80 else 18, Color.WHITE, RED.darkened(0.5))
	var band := Rect2(r.position.x, photo.end.y - band_tall / 2, r.size.x, band_tall)
	draw_rect(band.grow_individual(0, 2, 0, 2), BLACK)
	draw_rect(band, GRAY if used else RED)
	if short:
		for i in 2:
			squeeze(Kit.HEAVY, named[i], r.get_center().x, band.position.y + 10 + i * 18, 20, Color.WHITE, r.size.x - 6)
	else:
		squeeze(lean if words else Kit.HEAVY, " ".join(named), r.get_center().x, band.get_center().y, 22 if words else 20, Color.WHITE, r.size.x - (14 if words else 2))
	if words:
		var left := Rect2(r.position.x + 3, band.end.y + 2, r.size.x - 6, r.end.y - band.end.y - 5)
		if effect:
			draw_rect(left, GOLD)
			squeeze(lean, effect, r.get_center().x, left.position.y + 13, 20, BLACK, left.size.x - 6)
		if card.get("upgrades", []):
			squeeze(Kit.BOLD, Perks.line(Perks.CARD_UPGRADE, "WINDOW"), r.get_center().x, left.end.y - 11, 20, Color("0a4f1c") if effect else BARS, left.size.x - 6)
		for i in lines.size():
			squeeze(Kit.BOLD, lines[i], r.get_center().x, left.position.y + (33 if effect else 15) + i * 18, 20, BLACK if effect else DIM_WORDS if used else Color.WHITE, left.size.x - 6)
	elif effect:
		var strip_ := Rect2(r.position.x + 2, r.end.y - foot - 1, r.size.x - 4, foot)
		draw_rect(strip_, GOLD)
		squeeze(Kit.BOLD, effect, strip_.get_center().x, strip_.get_center().y, 20, BLACK, strip_.size.x - 2)
	if used:
		stamp(Vector2(r.get_center().x, photo.get_center().y - band_tall / 4), r.size.x * (0.9 if words else 1.02), "USED")


func stamp(center: Vector2, wide: float, words: String) -> void:
	draw_set_transform(center, -0.14)
	var r := Rect2(-wide / 2, -18, wide, 36)
	draw_rect(r.grow(3), BLACK)
	draw_rect(r, Color("e8ecf0"))
	Kit.text(self, lean, words, 0, 0, 27, BLACK, 0, wide)
	draw_set_transform(Vector2.ZERO)


# -- the discard pile, opened ----------------------------------------------------------------


func list_rect(count: int) -> Rect2:
	var left := left_edge() + pile_wide() + 12
	var whole := right_edge() - left - 4
	var top := field_rect().position.y - 2
	var full := bottom_rect().end.y - top
	if count > ROW:
		return Rect2(left, top, whole, full)
	var cell := (whole - 24 - (ROW - 1) * 9) / ROW
	var one := (full - 74 - 10) / 2 + 74
	return Rect2(left, bottom_rect().end.y - one, 24 + clampi(count, 4, ROW) * (cell + 9) - 9, one)


func close_rect(count: int) -> Rect2:
	var area := list_rect(count)
	return Rect2(area.end.x - 130, area.position.y + 9, 116, 46)


## Every card in it, newest first. "cards" is the pile, its last card on top. More than FULL_LIST stand closer, with only their names.
func discard_list(cards: Array) -> void:
	var area := list_rect(cards.size())
	draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, 0.55))
	discard(cards, true)
	panel(area, FACE, true)
	loud("DISCARD PILE", area.position.x + 20, area.position.y + 32, 32, GOLD, -1, 0)
	var after := area.position.x + 36 + Kit.width(lean, "DISCARD PILE", 32)
	var says: String = ["EMPTY", "1 CARD"][cards.size()] if cards.size() < 2 else "%d CARDS, NEWEST FIRST" % cards.size()
	Kit.text(self, Kit.BOLD, says, after, area.position.y + 33, 22, Color.WHITE, -1, close_rect(cards.size()).position.x - after - 8)
	var words := cards.size() <= FULL_LIST
	var columns := ROW if words else maxi(8, ceili(cards.size() / 3.0))
	var whole := right_edge() - left_edge() - pile_wide() - 16
	var cell := (whole - 24 - (columns - 1) * 9) / columns
	var rows := maxi(1, ceili(cards.size() / float(columns)))
	var tall := minf((area.size.y - 74 - (rows - 1) * 10) / rows, 999.0 if words else 210.0)
	for i in cards.size():
		var r := Rect2(area.position.x + 14 + i % columns * (cell + 9), area.position.y + 63 + i / columns * (tall + 10), cell - 3, tall)
		face_up(r, cards[-1 - i], words)
		if i == 0 and words:
			var tag := Rect2(r.end.x - 78, r.position.y + 4, 74, 22)
			draw_rect(tag, GOLD)
			Kit.text(self, Kit.BOLD, "NEWEST", tag.get_center().x, tag.get_center().y, 20, BLACK, 0, 74)
