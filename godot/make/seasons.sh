#!/bin/sh
# How many simulated runs end FIRED, ELIMINATED, or CHAMPION: make/seasons.sh [runs of each, 140 by default] [first run] [difficulty, or all] [player ...]
# A player is good (the default), new, or a good one that keeps to one plan: "good RUN", "good PASS", "good BALANCED", "good DEFENSE", "good ONE DEEP PASS".
# "good POWER", "good BIG PLAY", "good TURNOVER", and "good STAMINA" favor one kind of upgrade; plain good buys a mix. None may run away from the others:
#     make/seasons.sh 280 1 standard good "good POWER" "good BIG PLAY" "good TURNOVER" "good STAMINA"
# "good LB", or "good RB QB", puts every upgrade into those players. Neither may beat a mix. "good MIX LB" shares out the offense's, and puts every defender's into him.
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
out=$(mktemp -d)
each=$(((${1:-140} + 6) / 7))
first=${2:-1}
levels=${3:-all}
[ "$levels" = all ] && levels="easy standard hard"
[ $# -gt 3 ] && shift 3 || set -- good
for part in 0 1 2 3 4 5 6; do
	for level in $levels; do
		for player in "$@"; do
			"$godot" --headless --path . --script tests/season.gd -- "$each" "$level" "$player" $((first + part * each))
		done
	done >"$out/$part" 2>&1 &
done
wait
grep -h -E "ERROR|WRONG" "$out"/*
cat "$out"/* | PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python make/seasons_table.py
rm -rf "$out"
