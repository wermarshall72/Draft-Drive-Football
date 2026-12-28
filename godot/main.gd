extends Control
## The trial's looks. Keys 1 to 9 change the look (9 is the chosen one, and left and right change its screen); pointing at (or tapping) a card picks it. Cards can't be played yet.
## `-- shots` saves every picture to docs/mockups/godot/ and quits; `-- shots 2-chalkboard` saves one look's.

const Sample = preload("res://looks/sample.gd")
const Kit = preload("res://parts/kit.gd")
const LOOKS := {"1-night-game": preload("res://looks/look_night.gd"), "2-chalkboard": preload("res://looks/look_chalk.gd"),
	"3-game-day-poster": preload("res://looks/look_poster.gd"), "4-your-layout": preload("res://looks/look_yours.gd"),
	"5-steel": preload("res://looks/look_tough.gd"), "6-street": preload("res://looks/look_tough.gd"), "7-impact": preload("res://looks/look_tough.gd"),
	"8-impact-faces": preload("res://looks/look_impact.gd"),
	"9-final": preload("res://looks/look_final.gd")}
const STYLES := {"6-street": 1, "7-impact": 2}  # which of look_tough's styles
## name: [pixels, height the look is laid out in, notch side margin, bottom margin]
const SIZES := {"1280x720": [Vector2i(1280, 720), 720, 16, 16], "960x540": [Vector2i(960, 540), 720, 16, 16], "iphone-2556x1179": [Vector2i(2556, 1179), 640, 98, 36]}

var moment: Dictionary
var look: Control
var at := 8
var shown_size := Vector2i.ZERO


func _ready() -> void:
	moment = Sample.moment()
	moment.numbers = await _paint_numbers()
	if "shots" in OS.get_cmdline_user_args():
		await _save_pictures()
		get_tree().quit()
		return
	get_window().size_changed.connect(_resized)
	get_window().title = "Draft Drive Football: left and right change the screen"
	_show()


func _resized() -> void:  # setting the layout size below also counts as a resize: build once, afterwards
	if get_window().size != shown_size:
		_show.call_deferred()


func _show() -> void:
	shown_size = get_window().size
	if look:
		look.queue_free()
	look = LOOKS.values()[at].new()
	if LOOKS.keys()[at] in STYLES:
		look.style = STYLES[LOOKS.keys()[at]]
	var pixels := Vector2(get_window().size)
	var wide := pixels.x / pixels.y > 1.9
	get_window().content_scale_size = Vector2i(roundi(640 * pixels.x / pixels.y), 640) if wide else Vector2i(1280, 720)
	var area := get_viewport_rect().size
	look.size = area
	look.setup(moment, Rect2(98, 10, area.x - 196, area.y - 46) if wide else Rect2(Vector2(16, 12), area - Vector2(32, 28)), wide)
	look.mouse_filter = MOUSE_FILTER_IGNORE  # this screen hears the mouse for it
	add_child(look)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and event.keycode in [KEY_1, KEY_2, KEY_3, KEY_4, KEY_5, KEY_6, KEY_7, KEY_8, KEY_9]:
		at = event.keycode - KEY_1
		_show()
	elif event is InputEventKey and event.pressed and event.keycode in [KEY_LEFT, KEY_RIGHT] and look.has_method("show_view"):
		look.next_view(1 if event.keycode == KEY_RIGHT else -1)
	elif look and (event is InputEventMouseMotion or event is InputEventScreenTouch or event is InputEventMouseButton):
		look.picked = look.card_at(event.position)


func _gui_input(event: InputEvent) -> void:
	_unhandled_input(event)


func _paint_numbers() -> Texture2D:
	var room := SubViewport.new()
	room.size = Vector2i(1600, 200)
	room.transparent_bg = true
	room.render_target_update_mode = SubViewport.UPDATE_ONCE
	room.add_child(preload("res://looks/yard_numbers.gd").new())
	add_child(room)
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var picture := room.get_texture().get_image()
	picture.generate_mipmaps()
	room.queue_free()
	return ImageTexture.create_from_image(picture)


func _save(room: SubViewport, path: String) -> void:
	for i in 3:
		await get_tree().process_frame
	for i in 2:
		RenderingServer.force_draw(false)
	var picture := room.get_texture().get_image()
	if picture.get_data().count(picture.get_data()[0]) > picture.get_data().size() * 0.9:
		print("CHECK blank picture: ", path)
	picture.save_png(path)


func _save_pictures() -> void:
	var folder := ProjectSettings.globalize_path("res://").path_join("../docs/mockups/godot")
	if OS.has_environment("SHOTS_TO"):  # a scratch folder: the Deep Pass picked, the longest window
		folder = OS.get_environment("SHOTS_TO")
	DirAccess.make_dir_recursive_absolute(folder)
	var only := OS.get_cmdline_user_args()
	for look_name in LOOKS:
		if only.size() > 1 and look_name not in only:
			continue
		for size_name in SIZES:
			var shape: Array = SIZES[size_name]
			var room := SubViewport.new()
			room.size = shape[0]
			room.size_2d_override = Vector2i(roundi(float(shape[1]) * shape[0].x / shape[0].y), shape[1])
			room.size_2d_override_stretch = true
			room.msaa_2d = Viewport.MSAA_4X
			room.render_target_update_mode = SubViewport.UPDATE_ALWAYS
			add_child(room)
			var one: Control = LOOKS[look_name].new()
			one.name = look_name
			if look_name in STYLES:
				one.style = STYLES[look_name]
			one.size = room.size_2d_override
			for switch in ["dark", "close"]:  # the choices being asked about, like LOOK_DARK=1
				if OS.has_environment("LOOK_" + switch.to_upper()):
					one.set(switch, true)
			if OS.has_environment("LOOK_TYPE"):
				one.type = int(OS.get_environment("LOOK_TYPE"))
			if OS.has_environment("LOOK_BODY"):
				one.body = true
			if OS.has_environment("LOOK_EYES"):
				one.eyes = true
			if OS.has_environment("LOOK_WEAR"):
				one.wear = float(OS.get_environment("LOOK_WEAR"))
			if OS.has_environment("LOOK_BARE"):
				one.set("shields", false)
			var phone: bool = shape[1] == 640
			var top := 10 if phone else 12
			one.setup(moment, Rect2(shape[2], top, one.size.x - 2 * shape[2], one.size.y - top - shape[3]), phone)
			room.add_child(one)
			if one.has_method("show_view"):
				for shot in one.SHOTS:
					one.show_view(shot[0])
					one.picked = shot[1]
					one.settle()
					await _save(room, folder.path_join("final-%s%s-%s.png" % [shot[0], "" if shot[1] < 0 else "-picked", size_name]))
				room.queue_free()
				continue
			for pick in ([-1, 1] if folder.contains("mockups") else [-1, 1, 3]):
				one.picked = pick
				one.settle()
				await _save(room, folder.path_join("%s-%s%s.png" % [look_name, size_name, "" if pick < 0 else "-picked" if pick == 1 else "-deep"]))
			room.queue_free()
	for problem in Kit.problems:
		print("CHECK ", problem)
	print("Saved pictures in ", folder.simplify_path())
