#!/bin/sh
# What coaches, the coin, Challenge, three and four cards, and the try-out page look like at three sizes, into docs/mockups/godot/step1 (or $SHOTS_TO).
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
limit() { perl -e 'alarm 70; exec @ARGV' "$@"; }
export SHOTS_TO="${SHOTS_TO:-$(cd .. && pwd)/docs/mockups/godot/step1}"
mkdir -p "$SHOTS_TO"
"$godot" --headless --path . --import 2>&1 | grep -E "ERROR|error" && exit 1
for size in 1280x720 960x540 iphone-2556x1179; do
	limit "$godot" --path . --disable-vsync --resolution 320x180 --script tests/step_pictures.gd -- $size 2>&1 | grep -E "CHECK|ERROR|PICTURES|at:" | sort | uniq -c | head -20 &
done
wait
