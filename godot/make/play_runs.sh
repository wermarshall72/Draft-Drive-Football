#!/bin/sh
# Whole runs through the real screens in the real window: by mouse and by touch, a strong team and a poor one, with the playtest log and without. About a minute.
# Windows open while it runs. Saves go to temporary folders.
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
"$godot" --headless --path . --import 2>&1 | grep -E "ERROR|error" && exit 1
run() {
	DRAFT_DRIVE_SAVE_FOLDER=$(mktemp -d) perl -e 'alarm 170; exec @ARGV' "$godot" --path . --disable-vsync --resolution 960x540 --script tests/play_run.gd -- "$@" 2>&1 | grep -E "RUN|WRONG|ERROR|at:|wrong" | cut -c1-500 | head -20
}
run mouse strong log &
run touch strong nolog 1200x554 &
run mouse poor nolog &
run touch poor log 1200x554 &
wait
