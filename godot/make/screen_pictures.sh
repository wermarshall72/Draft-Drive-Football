#!/bin/sh
# The shop, draft, coach pick, and result at three sizes, the match in their look, and all of it side by side, into docs/mockups/godot/step4/round3 (or $SHOTS_TO).
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
limit() { perl -e 'alarm 70; exec @ARGV' "$@"; }
export SHOTS_TO="${SHOTS_TO:-$(cd .. && pwd)/docs/mockups/godot/step4/round3}"
mkdir -p "$SHOTS_TO"
"$godot" --headless --path . --import 2>&1 | grep -E "ERROR|error" && exit 1
draw() { limit "$godot" --path . --disable-vsync --resolution 320x180 --script "tests/$1.gd" -- $2 2>&1 | grep -E "CHECK|ERROR|PICTURES|at:" | sort | uniq -c | head -20; }
for size in 1280x720 960x540 iphone-2556x1179; do
	draw screen_pictures $size &
done
for size in 1280x720 iphone-2556x1179; do
	draw match_look "$size new" &
done
wait
draw screen_pictures sheets
