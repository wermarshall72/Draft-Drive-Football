#!/bin/sh
# The picked looks of the missing screens, at three sizes and side by side, and the main menu moving, into docs/mockups/godot/step4b/final (or $SHOTS_TO).
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
export SHOTS_TO="${SHOTS_TO:-$(cd .. && pwd)/docs/mockups/godot/step4b/final}"
mkdir -p "$SHOTS_TO"
"$godot" --headless --path . --import 2>&1 | grep -E "ERROR|error" && exit 1
draw() { perl -e 'alarm 100; exec @ARGV' "$godot" --path . --disable-vsync --resolution 320x180 --script tests/look_pictures.gd -- $1 2>&1 | grep -E "CHECK|ERROR|PICTURES|at:" | sort | uniq -c | head -40; }
for size in 1280x720 960x540 iphone-2556x1179 moving; do
	draw $size &
done
wait
draw sheets
