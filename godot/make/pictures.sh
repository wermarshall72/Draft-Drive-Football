#!/bin/sh
# Every moment of a real match at three sizes, side by side, into docs/mockups/godot/match (or $SHOTS_TO).
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
limit() { perl -e 'alarm 70; exec @ARGV' "$@"; }  # a mistake can't leave it waiting forever
export SHOTS_TO="${SHOTS_TO:-$(cd .. && pwd)/docs/mockups/godot/match}"
mkdir -p "$SHOTS_TO"
"$godot" --headless --path . --import 2>&1 | grep -E "ERROR|error" && exit 1
for size in 1280x720 960x540 iphone-2556x1179; do
	limit "$godot" --path . --disable-vsync --resolution 320x180 --script tests/pictures.gd -- $size 2>&1 | grep -E "CHECK|ERROR|PICTURES|at:" | sort | uniq -c | head -20 &
done
wait
