extends Control
## For testing only: the try-out page, then a match by itself. The game is game.gd.   Godot --path godot res://match.tscn

const Kit = preload("res://parts/kit.gd")
const Screen = preload("res://match_screen.gd")
const TryOut = preload("res://try_out.gd")

var screen := Screen.new()
var try_out := TryOut.new()


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	for page in [screen, try_out]:
		add_child(page)
	screen.last_answers = [Screen._answer("go", "PLAY AGAIN", "A NEW RIVAL"), Screen._answer("leave", "TRY-OUT", "CHANGE YOUR TEAM", false)]
	try_out.play.connect(_play)
	try_out.back.connect(show_match)
	for signal_ in [screen.leave, screen.pause, screen.book]:
		signal_.connect(show_try_out)
	screen.over.connect(func(): screen.start(randi()))
	show_try_out()
	if get_viewport() == get_window():
		get_window().title = "Draft Drive Football: try-out"
		get_window().size_changed.connect(_fit)
		_fit()


func _play(team: Dictionary) -> void:
	screen.start(randi(), team)
	show_match()


func show_match() -> void:
	_show(true)


func show_try_out() -> void:
	try_out.playing = screen.game != null and screen.game.phase != screen.P.OVER
	_show(false)


func _show(playing: bool) -> void:
	screen.visible = playing
	screen.set_process(playing)
	try_out.visible = not playing
	try_out.page.queue_redraw()


func _fit() -> void:
	var made := Kit.shape(Vector2(get_window().size))
	if Vector2(get_window().content_scale_size) != made[0]:
		get_window().content_scale_size = Vector2i(made[0])
	lay_out(made)


func lay_out(made: Array) -> void:
	for page in [screen, try_out]:
		page.fit_to(made[0], made[1], made[2])


func _input(event: InputEvent) -> void:
	(screen if screen.visible else try_out).hear(event)
