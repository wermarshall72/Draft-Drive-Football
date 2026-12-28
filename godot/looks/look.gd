extends Control
## What every look shares: the real moment, its safe area, and which card is picked (pointed at, or tapped once).

const Kit = preload("res://parts/kit.gd")
const Rules = preload("res://looks/old_play_rules.gd")

var now := {}
var safe := Rect2()  # clear of a phone's notch and home bar
var phone := false
var picked := -1
var lift := [0.0, 0.0, 0.0, 0.0]


func setup(moment: Dictionary, area: Rect2, on_phone: bool) -> void:
	now = moment
	safe = area
	phone = on_phone


func settle() -> void:  # finish every movement at once
	for i in 4:
		lift[i] = 1.0 if i == picked else 0.0
	queue_redraw()


func _process(delta: float) -> void:
	for i in 4:
		var goal := 1.0 if i == picked else 0.0
		if lift[i] != goal:
			lift[i] = move_toward(lerpf(lift[i], goal, 1.0 - exp(-18.0 * delta)), goal, delta * 0.4)
			queue_redraw()


func card_rect(_index: int) -> Rect2:
	return Rect2()


func card_at(point: Vector2) -> int:
	for i in range(3, -1, -1):
		if card_rect(i).has_point(point):
			return i
	return -1


## A card's chances: [name, percent]. A run can't be an incompletion.
func chances(card: Dictionary) -> Array:
	var rows := [["BIG PLAY", card.big_play], ["TURNOVER", card.turnover]]
	if card.miss:
		rows.append(["INCOMPLETION", card.miss])
	return rows


func details(card: Dictionary) -> Array:
	var play: Dictionary = Rules.PLAYS[card.family]
	return [
		["BIG PLAY", "%d TO %d MORE YARDS" % play.big_yards],
		["LOSS %d%%" % card.loss if Rules.is_run(card.family) else "SACK %d%%" % card.loss, "LOSE %d TO %d YARDS" % play.loss_yards],
		["CLOCK", "USES %d SECONDS" % card.seconds],
	]
