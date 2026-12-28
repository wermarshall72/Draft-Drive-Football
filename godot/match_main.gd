extends Control
## The window: the try-out page, then the match. It gives them a safe area for this shape of screen, and passes on the
## mouse and touch.

const Screen = preload("res://match_screen.gd")
const TryOut = preload("res://try_out.gd")

var screen := Screen.new()
var try_out := TryOut.new()


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	for page in [screen, try_out]:
		add_child(page)
	try_out.play.connect(_play)
	try_out.back.connect(show_match)
	screen.leave.connect(show_try_out)
	show_try_out()
	if get_viewport() == get_window():
		get_window().title = "Draft Drive Football: match trial"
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


## A phone held sideways is laid out less tall, so everything is bigger on it.
static func shape(pixels: Vector2) -> Array:
	var on_phone := pixels.x / pixels.y > 1.9
	var whole := Vector2(roundf(640 * pixels.x / pixels.y), 640) if on_phone else Vector2(1280, 720).max(Vector2(roundf(720 * pixels.x / pixels.y), roundf(1280 * pixels.y / pixels.x)))
	return [whole, Rect2(98, 10, whole.x - 196, whole.y - 46) if on_phone else Rect2(Vector2(16, 12), whole - Vector2(32, 28)), on_phone]


func _fit() -> void:
	var made := shape(Vector2(get_window().size))
	if Vector2(get_window().content_scale_size) != made[0]:
		get_window().content_scale_size = Vector2i(made[0])
	lay_out(made)


func lay_out(made: Array) -> void:
	for page in [screen, try_out]:
		page.fit_to(made[0], made[1], made[2])


func _input(event: InputEvent) -> void:
	(screen if screen.visible else try_out).hear(event)
