#!/bin/sh
# Saves every picture, the three looks at the same time.
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
for look in 1-night-game 2-chalkboard 3-game-day-poster; do
	"$godot" --path . --disable-vsync --resolution 320x180 -- shots $look 2>&1 | grep -E "CHECK|ERROR|Saved" &
done
wait
