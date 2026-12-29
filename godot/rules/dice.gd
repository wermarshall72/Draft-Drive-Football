extends RefCounted
## One seeded stream of chance. Every use has its own, so one can never move another.

var _rng := RandomNumberGenerator.new()


func _init(name := "", number := 0) -> void:
	_rng.seed = number_from("%s-%d" % [name, number])


## Our own way to turn words into a number (FNV-1a, 64 bits), so no engine update can change what a seed means.
static func number_from(words: String) -> int:
	var made := -3750763034362895579
	for byte in words.to_utf8_buffer():
		made = (made ^ byte) * 1099511628211  # too large a number wraps around, always the same way
	return made


## Exactly where the stream is, as text: JSON would round a number this large.
func to_text() -> String:
	return str(_rng.state)


func from_text(text: String) -> void:
	_rng.state = text.to_int()


func roll() -> float:  # 0 up to 1
	return minf(_rng.randf(), 0.99999999)  # Godot's own can be exactly 1, and 100% must mean every time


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
