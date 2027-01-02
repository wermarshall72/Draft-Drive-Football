#!/bin/sh
# How often the first hand of a drive leaves only one scheme the rival could have called: make/first_hand.sh [runs, 70 by default] [first run] [difficulty]
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
out=$(mktemp -d)
each=$(((${1:-70} + 6) / 7))
for part in 0 1 2 3 4 5 6; do
	"$godot" --headless --path . --script tests/first_hand.gd -- "$each" $((${2:-1} + part * each)) "${3:-standard}" >"$out/$part" 2>&1 &
done
wait
grep -h -E "ERROR|WRONG" "$out"/* | sort | uniq -c | head -5
cat "$out"/* | PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python make/first_hand_table.py
rm -rf "$out"
