extends RefCounted
## One seeded stream of chance. Every use has its own, so one can never move another.

var _rng := RandomNumberGenerator.new()


func _init(name := "", number := 0) -> void:
	_rng.seed = hash("%s-%d" % [name, number])


func roll() -> float:  # 0 up to 1
	return _rng.randf()


func between(low: int, high: int) -> int:  # both ends count
	return _rng.randi_range(low, high)


func gauss(middle: float, spread: float) -> float:
	return _rng.randfn(middle, spread)


func shuffled(cards: Array) -> Array:
	var mixed := cards.duplicate()
	for i in range(mixed.size() - 1, 0, -1):
		var j := _rng.randi_range(0, i)
		var held = mixed[i]
		mixed[i] = mixed[j]
		mixed[j] = held
	return mixed


func weighted(weights: Array) -> int:  # an index
	var left: float = roll() * weights.reduce(func(a, b): return a + b, 0.0)
	for i in weights.size():
		left -= weights[i]
		if left < 0:
			return i
	return weights.size() - 1
