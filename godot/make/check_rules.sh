#!/bin/sh
# Every rules check, side by side: the rules, every item, 6,000 random matches with random items, and 300 whole matches against the Python game.
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
out=$(mktemp -d)
"$godot" --headless --path . --import 2>&1 | grep -E "ERROR|error" 
"$godot" --headless --path . --script tests/test_rules.gd >"$out/rules" 2>&1 &
"$godot" --headless --path . --script tests/test_items.gd >"$out/items" 2>&1 &
"$godot" --headless --path . --script tests/test_screen.gd >"$out/screen" 2>&1 &
for part in 0 1 2 3; do
	"$godot" --headless --path . --script tests/random_matches.gd -- 1500 $((part * 1500)) >"$out/$part" 2>&1 &
done
(PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python make/record_python.py "$out/recorded.json" 300 &&
	RECORDED="$out/recorded.json" "$godot" --headless --path . --script tests/compare_python.gd >"$out/python" 2>&1) &
wait
grep -h -v -E "^Godot|^$" "$out"/rules "$out"/items "$out"/screen "$out"/python "$out"/0; grep -h -E "WRONG|ERROR|RANDOM" "$out"/1 "$out"/2 "$out"/3 | cut -c1-110
