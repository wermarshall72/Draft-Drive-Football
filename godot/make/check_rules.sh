#!/bin/sh
# Every rules check, side by side: the rules, 6,000 random matches, and 300 whole matches against the Python game.
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
out=$(mktemp -d)
"$godot" --headless --path . --import 2>&1 | grep -E "ERROR|error" 
for part in 0 1 2; do
	"$godot" --headless --path . --script tests/test_rules.gd -- 2000 $((part * 2000)) >"$out/$part" 2>&1 &
done
(PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python make/record_python.py "$out/recorded.json" 300 &&
	RECORDED="$out/recorded.json" "$godot" --headless --path . --script tests/compare_python.gd >"$out/python" 2>&1) &
wait
cat "$out"/0 "$out"/python; grep -h -E "WRONG|ERROR|RANDOM" "$out"/1 "$out"/2 | cut -c1-60
