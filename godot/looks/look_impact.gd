extends "res://looks/look_tough.gd"
## IMPACT, as chosen: clean, the player's own layout, and the game's perk heads instead of helmets.
## The perks are only faces and names here; the trial's rules don't use them yet.

const Faces = preload("res://parts/faces.gd")
const TYPES := [preload("res://art/fonts/Block-Heavy.ttf"), preload("res://art/fonts/Wide-Heavy.ttf"), preload("res://art/fonts/Wide-Spur.ttf")]
const POSES := ["lineman", "running_back", "quarterback", "wide_receiver"]
const WHO := ["iron_man", "home_run", "clutch", "wild_card"]

var type := 2  # which letters: 0 tall, 1 wide, 2 wide with spurs
var slot := 0  # the card being drawn
var _heads := {}  # pictures stay loaded while they are on screen
var body := false  # the whole upper body, not a close-up


func _ready() -> void:
	style = 2
	wear = 0.0
	super()
	lean = _leaning(TYPES[type], 0.28 if type == 0 else 0.16)


## The largest size, up to the one asked for, that fits.
func _fit(words: String, tall: int, room: float) -> int:
	while tall > 20 and Kit.width(lean, words, tall) > room:
		tall -= 1
	return tall


func _team(side: int) -> Color:
	return [Color("2340c4"), Color("cf2a26")][side]


func _score(_c: Dictionary) -> void:
	var tall := 50.0 if phone else 60.0
	var wide := 384.0
	for side in 2:
		var area := Rect2(safe.position.x if side == 0 else safe.end.x - wide - 8, safe.position.y, wide, tall)
		_panel(area, _team(side), 30 + side)
		var mid := area.get_center().y
		var plate := Rect2(area.end.x - 92 if side == 0 else area.position.x + 10, area.position.y + 4, 76, tall - 8)
		_poly(_slant(plate, 8), BLACK)
		_loud(lean, str(now.score[side]), plate.get_center().x + 4, mid, 42, Color.WHITE, 0)
		var name: String = [now.you, now.rival][side]
		_loud(lean, name, area.position.x + 24 if side == 0 else area.end.x - 18, mid, _fit(name, 34, 240), Color.WHITE, -1 if side == 0 else 1)
		if side == now.get("has_ball", 0):
			var past := 56 + Kit.width(lean, name, _fit(name, 34, 240))
			Kit.football(self, Vector2(area.position.x + past if side == 0 else area.end.x - past + 4, mid), 36, -0.3)
	var middle := safe.get_center().x
	var words: String = now.get("headline", "%s & %d" % [Kit.ordinal(now.down), now.to_go])
	_loud(lean, words, middle, safe.position.y + tall * 0.33, _fit(words, 34 if phone else 38, safe.size.x - 830), HEAT[2], 0, 10)
	_loud(Kit.BOLD, "%s  %s" % [now.half, now.clock], middle, safe.position.y + tall * 0.88, 22, Color.WHITE, 0, 6)


func _face(family: int, middle: float, chin: float, tall: float, bottom: float) -> void:
	_head("%s-%s" % [POSES[family] if body else "close_up", WHO[family]], middle, chin, tall, bottom, card_rect(slot).grow(5))


func _head(name: String, middle: float, chin: float, tall: float, bottom: float, edge: Rect2) -> void:
	if not _heads.has(name):
		_heads[name] = load("res://art/heads/%s.png" % name)
	var art: Texture2D = _heads[name]
	var face: Rect2 = Faces.FACES[name]
	var by := tall / face.size.y
	var top := chin - face.end.y * by
	var kept := minf(art.get_height(), (bottom - top) / by)
	var left := middle - face.get_center().x * by
	# whatever would reach the next card stays off it
	var start := maxf(0, (edge.position.x - left) / by)
	var from := Rect2(start, 0, minf(art.get_width(), (edge.end.x - left) / by) - start, kept)
	draw_texture_rect_region(art, Rect2(left + from.position.x * by, top, from.size.x * by, kept * by), from)


func _card(index: int, _c: Dictionary) -> void:
	var card: Dictionary = now.hand[index]
	var play: Dictionary = Rules.PLAYS[card.family]
	var color: Color = RUNS[2] if Rules.is_run(card.family) else PASSES[2]
	var quiet := Color("dde3ea")
	slot = index
	var area := card_rect(index)
	draw_set_transform(Vector2(0, -12) * lift[index])
	_panel(area, FACES[2], 1, index == picked)
	var x := area.position.x
	var middle := area.get_center().x
	var photo := Rect2(area.position + Vector2(3, 3), Vector2(area.size.x - 6, 136))
	var back := PackedVector2Array([photo.position + Vector2(8, 2), Vector2(photo.end.x + 7, photo.position.y + 2), Vector2(photo.end.x + 3, photo.end.y), Vector2(photo.position.x + 4, photo.end.y)])
	draw_colored_polygon(back, color.darkened(0.3))
	var burst := Vector2(middle, photo.position.y + 70)
	for i in 18:
		var a := TAU * i / 18
		for piece in Geometry2D.intersect_polygons(PackedVector2Array([burst, burst + Vector2.from_angle(a) * 260, burst + Vector2.from_angle(a + 0.17) * 260]), back):
			draw_colored_polygon(piece, color)
	if body:
		_face(card.family, middle + [2, -8, 0, -16][card.family], photo.end.y - 68, 56, photo.end.y - 4)
	else:
		_face(card.family, middle - 6, photo.end.y - 42, 84, photo.end.y - 4)
	var band := Rect2(x - 7, photo.end.y - 34, area.size.x + 10, 38)
	_poly(_slant(band, 10), BLACK)
	_poly(_slant(band.grow_individual(-4, -4, -4, -4), 9), color)
	var name: String = Rules.NAMES[card.family]
	_loud(lean, name, middle + 2, photo.end.y - 15, _fit(name, 31 if type == 0 else 27, 214), Color.WHITE, 0, 9)
	var top := photo.position.y + 4
	Kit.symbol(self, card.family, Vector2(x + 26, top + 23), 34, BLACK, BLACK, BLACK)
	Kit.symbol(self, card.family, Vector2(x + 24, top + 21), 31, Color.WHITE, color.darkened(0.5))
	var tired: bool = card.power < card.full_power
	var chip := Rect2(area.end.x - 66, top, 64, 48)
	_poly(_slant(chip, 5), BLACK)
	Kit.text(self, Kit.BOLD, Rules.LEADS[card.family], chip.get_center().x + 3, top + 13, 20, Color.WHITE, 0)
	Kit.text(self, lean, str(card.power), chip.get_center().x + 1, top + 34, 28 if type == 0 else 24, Color("ff6a5e") if tired else Color.WHITE, 0)
	for good in 2:
		var scheme: int = Rules.OPPOSITES[card.family] if good == 1 else card.family
		var tile := Rect2(x + 8 if good == 1 else area.end.x - 41, photo.end.y - 76, 34, 37)
		_poly(_cut(tile.grow(2), 8), BLACK)
		_poly(_cut(tile, 7), Color("1fae54") if good == 1 else Color("e02a26"), Color.WHITE, 2)
		Kit.shield(self, scheme, tile.get_center(), 30, RUNS[2] if Rules.is_run(scheme) else PASSES[2], Color.WHITE)
	# where it lands
	var y := photo.end.y + 4
	var words := "%d TO %d" % [card.low, card.high]
	var tall := _fit(words, 47 if type == 0 else 41, 158)
	var span := Kit.width(lean, words, tall) + 9 + Kit.width(Kit.BOLD, "YARDS", 20)
	_loud(lean, words, middle - span / 2, y + 24, tall, HEAT[2], -1, 9)
	Kit.text(self, Kit.BOLD, "YARDS", middle + span / 2, y + 24 + tall * 0.35 - 7, 20, quiet, 1)
	var bar := Rect2(x + 42, y + 50, area.size.x - 84, 15)
	draw_rect(bar.grow(3), BLACK)
	draw_rect(bar, Color("46505e"))
	var step: float = bar.size.x / (play.high - play.low + 1)
	var window := Rect2(bar.position.x + (card.low - play.low) * step, bar.position.y - 5, (card.high - card.low + 1) * step, 25)
	draw_rect(window.grow(3), BLACK)
	draw_rect(window, HEAT[2])
	Kit.text(self, Kit.BOLD, str(play.low), bar.position.x - 9, bar.get_center().y, 21, quiet, 1)
	Kit.text(self, Kit.BOLD, str(play.high), bar.end.x + 9, bar.get_center().y, 21, quiet)
	var rows := chances(card)
	for i in rows.size():
		var line := y + 83 + i * 19.5
		Kit.text(self, Kit.BOLD, rows[i][0], x + 13, line, 20, quiet)
		Kit.text(self, Kit.HEAVY, "%d%%" % rows[i][1], area.end.x - 44, line, 22, Color.WHITE, 1)
	for pip in 4:
		var spot := Rect2(area.end.x - 33, y + 121 - pip * 14.5, 20, 11)
		draw_rect(spot.grow(2), BLACK)
		draw_rect(spot, Color("46505e"))
		draw_rect(Rect2(spot.position, Vector2(20 * clampf(card.half_bars / 2.0 - pip, 0, 1), 11)), Color("35e06a"))
	if card.effect:
		var foot := Rect2(x + 3, area.end.y - 45, area.size.x - 6, 42)
		var lit: bool = card.effect_on
		draw_colored_polygon(PackedVector2Array([foot.position + Vector2(1, 0), Vector2(foot.end.x + 2, foot.position.y), foot.end, Vector2(foot.position.x, foot.end.y)]), HEAT[2] if lit else Color("525c6b"))
		var ink := BLACK if lit else Color.WHITE
		Kit.text(self, lean, card.effect, middle, foot.position.y + 12, 21 if type == 0 else 20, ink, 0)
		Kit.text(self, Kit.BOLD, Rules.effect_line(card.family, card.effect), middle, foot.position.y + 31, 20, ink, 0, foot.size.x - 4)
	draw_set_transform(Vector2.ZERO)


func _matrix(card: Dictionary, _c: Dictionary) -> void:
	var over := card_rect(picked)
	var wide := 352.0
	var tall := 194.0
	var area := Rect2(clampf(over.get_center().x - wide / 2, safe.position.x + 4, safe.end.x - wide - 4), maxf(over.position.y - 26 - tall, safe.position.y + (52 if phone else 64)), wide, tall)
	var from := _yard_x(now.spot) - 36
	var to := _yard_x(now.spot + card.high + 0.5) + 12
	if area.position.x < to and area.end.x > from:
		var left := from - wide - 6
		var go_left := left >= safe.position.x and (area.position.x - left < to - area.position.x or to + wide > safe.end.x - 4)
		area.position.x = left if go_left else to
	_panel(area, FACES[2], 1, true)
	var name: String = WHO[card.family].replace("_", " ").to_upper() + " " + Rules.LEADS[card.family]
	Kit.text(self, lean, name, area.get_center().x + 3, area.position.y + 18, _fit(name, 24, wide - 24), HEAT[2], 0)
	var play: Dictionary = Rules.PLAYS[card.family]
	var lines := ["BIG PLAY %d%%: %d TO %d MORE YARDS" % [card.big_play, play.big_yards[0], play.big_yards[1]],
		"%s %d%%: LOSE %d TO %d YARDS" % ["LOSS" if Rules.is_run(card.family) else "SACK", card.loss, play.loss_yards[0], play.loss_yards[1]], "USES %d SECONDS" % card.seconds]
	for i in 3:
		Kit.text(self, Kit.BOLD, lines[i], area.get_center().x + 3, area.position.y + 41 + i * 20, 20, Color.WHITE, 0, wide - 16)
	var cell := Vector2((wide - 24) / 2, 45)
	for scheme in 4:
		var rating := Rules.play_rating(card.family, scheme)
		var spot := Rect2(area.position + Vector2(10 + (scheme % 2) * (cell.x + 4), 94 + (scheme / 2) * (cell.y + 4)), cell)
		_poly(_cut(spot, 9), {GOOD = Color("1b9a49"), BAD = Color("d0231f"), OK = Color("525c6b")}[rating])
		Kit.shield(self, scheme, spot.position + Vector2(22, 22), 34, RUNS[2] if Rules.is_run(scheme) else PASSES[2], Color.WHITE)
		Kit.text(self, lean, rating, spot.position.x + 43, spot.position.y + 13, 21, Color.WHITE)
		Kit.text(self, Kit.MEDIUM, Rules.NAMES[scheme] + " D", spot.position.x + 43, spot.position.y + 33, 20, Color.WHITE, -1, cell.x - 44)
