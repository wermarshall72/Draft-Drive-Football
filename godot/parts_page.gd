extends Control
## Every part once, on one page. The match is drawn only from these.   Godot --path godot res://parts_page.tscn
## `-- save` writes docs/mockups/godot/match/parts.png and quits.

const Parts = preload("res://parts/card_parts.gd")
const Match = preload("res://rules/match.gd")
const Teams = preload("res://rules/teams.gd")


const TALL := Vector2(1280, 1540)

var _hand: Array
var _schemes: Array


func _ready() -> void:
	var game := Match.new(Teams.balanced(), Teams.make_rival("TREMORS", "cf2a26", true, true, [50, 50, 50, 50]), 5)
	game._new_drive(Match.YOU, 42)
	_hand = game.hand()
	game._new_drive(Match.RIVAL, 25)
	game._teams[0].last_scheme = 1
	_schemes = game.schemes()
	if "save" not in OS.get_cmdline_user_args():
		get_window().content_scale_size = Vector2i(TALL)
		_lay_out(self)
		return
	var room := SubViewport.new()
	room.size = Vector2i(TALL)
	room.msaa_2d = Viewport.MSAA_4X
	room.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(room)
	_lay_out(room)
	for i in 3:
		await get_tree().process_frame
		RenderingServer.force_draw(false)
	room.get_texture().get_image().save_png(ProjectSettings.globalize_path("res://").path_join("../docs/mockups/godot/match/parts.png"))
	get_tree().quit()


## A card draws from its layer's corner, so each gets a layer.
func _lay_out(on: Node) -> void:
	var page: Control = Parts.new(_page)
	page.fit_to(TALL, Rect2(16, 12, 1248, 692), false)
	on.add_child(page)
	for i in 4:
		for row in 2:
			if row == 0 and i >= _hand.size():
				continue
			var card: Control = Parts.new(func(q): q.play_card(_hand[i], {hot = i == 1}) if row == 0 else q.scheme_card(_schemes[i], i == 2))
			card.position = Vector2(222 + i * 212 + (106 * (4 - _hand.size()) if row == 0 else 0), 374 + row * 350)
			card.size = Parts.CARD
			on.add_child(card)
	var over: Control = Parts.new(func(q): q.matrix(_hand[2], q.card_rect(2, 3), 42))
	over.fit_to(TALL, Rect2(16, 12, 1248, 692), false)
	on.add_child(over)
	var result: Control = Parts.new(func(q): q.result({face = "close_up-wild_card", family = 3, title = "WILD CARD WR", band = "play", big = "+58 YARDS", note = "BIG PLAY!", loud_note = true, perk = "WILD CARD", perk_on = true}))
	result.fit_to(TALL, Rect2(16, 12, 1248, 692), false)
	result.position.y = 850
	on.add_child(result)


func _page(p) -> void:
	p.turf()
	var teams := [["OWLS", Parts.YOU], ["TREMORS", Color("cf2a26")]]
	p.score(teams, [14, 3], 0, "2ND & 6", "1ST HALF  5:12")
	p.grass(teams)
	p.field_window(46.5, 51.5)
	p.field_line(42, Parts.LINE)
	p.field_line(48, Color.WHITE, true)
	p.ball(60, 82, 0.8)
	p.ball(42, 42)
	p.shout("+22 YARDS", Parts.GOLD, 0.2, 70)
	p.button({rect = Rect2(20, 646, 112, 50), words = ["PLAYBOOK"]})
	p.button({rect = Rect2(1164, 646, 100, 50), words = ["PUNT"]})
	p.button({rect = Rect2(1164, 546, 100, 88), words = ["FIELD", "GOAL"], small = "65%"}, true)
	p.button({rect = Rect2(20, 1080, 268, 126), words = ["KICK"], small = "+1, ALWAYS GOOD", gold = true})
	p.button({rect = Rect2(304, 1080, 268, 126), words = ["GO FOR 2"], small = "1 PLAY FROM THE 3"})
	p.button({rect = Rect2(590, 1080, 196, 48), words = ["SKIP"]})
	p.chip(Rect2(590, 1148, 222, 34), "STOPPED!", Parts.GOOD)
	p.chip(Rect2(826, 1148, 222, 34), "BEAT YOU", Parts.BAD)
	p.chip(Rect2(1062, 1148, 200, 34), "SLOWED", Parts.RATINGS.OK)
	p.perk_line("CLUTCH", true, 940, 1100, 340)
