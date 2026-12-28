extends Node2D
## "10" to "50" side by side, painted once for the turf.
const HEAVY = preload("res://art/fonts/Block-Heavy.ttf")

func _draw() -> void:
	for i in 5:
		for side in 2:
			draw_string(HEAVY, Vector2(i * 320 + (72 if side == 0 else 176), 172), ["%d" % (i + 1), "0"][side], HORIZONTAL_ALIGNMENT_LEFT, -1, 210, Color.WHITE)
