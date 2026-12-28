extends SceneTree
## Points at and taps every card of every look in the real window, as a person would.
##     Godot --path godot --script tests/try_looks.gd

func _initialize() -> void:
	var main: Control = load("res://main.tscn").instantiate()
	root.add_child(main)
	while main.look == null:
		await process_frame
	var wrong := 0
	var tries := -1
	for shape in [Vector2i(1280, 720), Vector2i(960, 540), Vector2i(1300, 600)]:
		root.size = shape
		for key in range(KEY_1, KEY_9 + 1):
			for i in 3:
				await process_frame
			var press := InputEventKey.new()
			press.keycode = key
			press.pressed = true
			root.push_input(press)
			await process_frame
			if main.at != key - KEY_1:
				wrong += 1
			for touch in [false, true, false, true]:
				if main.look.has_method("show_view"):  # half the time on the defense screen
					tries += 1
					main.look.show_view("offense" if tries % 4 < 2 else "defense")
				for card in 4:
					var event: InputEvent = InputEventScreenTouch.new() if touch else InputEventMouseMotion.new()
					if touch:
						event.pressed = true
					event.position = root.get_final_transform() * main.look.card_rect(card).get_center()
					root.push_input(event)
					await process_frame
					if main.look.picked != card:
						wrong += 1
						print("WRONG: ", shape, " look ", main.at + 1, " touch ", touch, " card ", card, " picked ", main.look.picked)
	print("TRIED every card in 9 looks and 3 window shapes, wrong: ", wrong)
	quit(1 if wrong else 0)
