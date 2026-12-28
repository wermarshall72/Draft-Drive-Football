extends Control
## The window: it gives the match a safe area for this shape of screen, and passes on the mouse and touch.

const Screen = preload("res://match_screen.gd")

var screen := Screen.new()


func _ready() -> void:
	get_window().title = "Draft Drive Football: match trial"
	get_window().size_changed.connect(_fit)
	mouse_filter = MOUSE_FILTER_IGNORE
	add_child(screen)
	_fit()
	screen.start(randi())


## A phone held sideways is laid out less tall, so everything is bigger on it.
static func shape(pixels: Vector2) -> Array:
	var on_phone := pixels.x / pixels.y > 1.9
	var whole := Vector2(roundf(640 * pixels.x / pixels.y), 640) if on_phone else Vector2(1280, 720).max(Vector2(roundf(720 * pixels.x / pixels.y), roundf(1280 * pixels.y / pixels.x)))
	return [whole, Rect2(98, 10, whole.x - 196, whole.y - 46) if on_phone else Rect2(Vector2(16, 12), whole - Vector2(32, 28)), on_phone]


func _fit() -> void:
	var made := shape(Vector2(get_window().size))
	if Vector2(get_window().content_scale_size) != made[0]:
		get_window().content_scale_size = Vector2i(made[0])
	screen.fit_to(made[0], made[1], made[2])


func _input(event: InputEvent) -> void:
	screen.hear(event)
