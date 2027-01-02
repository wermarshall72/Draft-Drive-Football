#!/bin/sh
# Every rules check, side by side: the match's rules, every item, cards that aren't plays, the run around it, saving, stats and the screens' views, the shop's screen, 6,000 random matches, 120 random runs, and 300
# whole matches against the Python game. Saves go to a temporary folder.
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
out=$(mktemp -d)
export DRAFT_DRIVE_SAVE_FOLDER="$out/saves"
run() { name=$1; test=$2; shift 2; "$godot" --headless --path . --script "tests/$test.gd" -- "$@" >"$out/$name" 2>&1; }
"$godot" --headless --path . --import 2>&1 | grep -E "ERROR|error" 
run rules test_rules &
run items test_items &
run season test_season &
run special test_special_cards &
run screen test_screen &
run saving test_saving &
run stats test_stats &
run shop test_shop_screen &
for part in 0 1 2 3; do
	run "$part" random_matches 1500 $((part * 1500)) &
	run "seasons$part" random_seasons 30 $((part * 30)) &
done
(PYTHONDONTWRITEBYTECODE=1 ../.venv/bin/python make/record_python.py "$out/recorded.json" 300 &&
	RECORDED="$out/recorded.json" run python compare_python) &
wait
for name in rules items special season saving stats shop screen python 0 seasons0; do grep -v -E "^Godot|^$" "$out/$name" || echo "WRONG: $name said nothing"; done
grep -h -E "WRONG|ERROR|RANDOM|SEASONS" "$out"/1 "$out"/2 "$out"/3 "$out"/seasons1 "$out"/seasons2 "$out"/seasons3 | cut -c1-150
rm -rf "$out"
