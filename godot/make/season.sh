#!/bin/sh
# One whole run by a simulated player, in plain words: make/season.sh NUMBER easy|standard|hard [good | new | "good RUN"]. The same words always give the same season.
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
[ -d .godot ] || "$godot" --headless --path . --import >/dev/null 2>&1
"$godot" --headless --path . --script tests/season.gd -- "${1:-1}" "${2:-standard}" "${3:-good}" 2>&1 | grep -v "^Godot Engine"
