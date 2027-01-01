#!/bin/sh
# The game's own screens at three sizes and side by side, into docs/mockups/godot/step4c/built (or $SHOTS_TO). step4/round3, step4b/final, and step4c have the pictures they were built from.
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
limit() { perl -e 'alarm 160; exec @ARGV' "$@"; }
export SHOTS_TO="${SHOTS_TO:-$(cd .. && pwd)/docs/mockups/godot/step4c/built}"
mkdir -p "$SHOTS_TO"
"$godot" --headless --path . --import 2>&1 | grep -E "ERROR|error" && exit 1
draw() { limit "$godot" --path . --disable-vsync --resolution 320x180 --script "tests/$1.gd" -- $2 2>&1 | grep -E "CHECK|ERROR|PICTURES|at:" | sort | uniq -c | head -60; }
for size in 1280x720 960x540 iphone-2556x1179; do
	draw screen_pictures $size &
done
wait
draw screen_pictures sheets
