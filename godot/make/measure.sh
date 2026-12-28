#!/bin/sh
# How much each coach and perk moves a careful player's wins: make/measure.sh [matches, 4000 by default] [stamina]
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
out=$(mktemp -d)
for part in 0 1 2 3 4 5 6; do
	"$godot" --headless --path . --script tests/measure.gd -- "${1:-4000}" 100000 $part 7 $2 >"$out/$part" 2>&1 &
done
wait
grep -h -E "ERROR|WRONG" "$out"/*
cat "$out"/* | PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python make/measure_table.py
