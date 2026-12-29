#!/bin/sh
# One whole run by a simulated player, in plain words: make/season.sh NUMBER easy|standard|hard. The same number is always the same season.
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
[ -d .godot ] || "$godot" --headless --path . --import >/dev/null 2>&1
"$godot" --headless --path . --script tests/season.gd -- "${1:-1}" "${2:-standard}" 2>&1 | grep -v "^Godot Engine"
