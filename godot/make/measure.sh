#!/bin/sh
# How much each item moves the good simulated player's wins: make/measure.sh [coaches | perks | plays | upgrades | transfers | trimming | piles | together | stats | shares | challenge] [matches, 1000 by default] [first match]
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
out=$(mktemp -d)
for part in 0 1 2 3 4 5 6; do
	"$godot" --headless --path . --script tests/measure.gd -- "${1:-coaches}" "${2:-1000}" "${3:-100000}" $part 7 >"$out/$part" 2>&1 &
done
wait
grep -h -E "ERROR|WRONG" "$out"/*
cat "$out"/* | PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python make/measure_table.py
rm -rf "$out"
