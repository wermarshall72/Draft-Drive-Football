#!/bin/sh
# How many simulated runs end FIRED, ELIMINATED, or CHAMPION on each difficulty: make/seasons.sh [runs on each, 200 by default]
cd "$(dirname "$0")/.." || exit 1
godot=tools/Godot.app/Contents/MacOS/Godot
out=$(mktemp -d)
each=$((${1:-200} / 2))
for level in easy standard hard; do
	for part in 0 1; do
		"$godot" --headless --path . --script tests/season.gd -- "$each" $level $((part * each + 1)) many >"$out/$level$part" 2>&1 &
	done
done
wait
grep -h -E "ERROR|WRONG" "$out"/*
cat "$out"/* | awk -F'|' '$1 == "RUN" { n[$2]++; e[$2 $3]++; w[$2] += $4; l[$2] += $5; for (i = 1; i <= length($6); i++) { r = substr($6, i, 1); if (r != "B") { g[$2, i]++; if (r == "W") v[$2, i]++ } } }
	END { split("EASY STANDARD HARD", order, " "); for (o = 1; o <= 3; o++) { d = order[o]; if (n[d]) {
		printf "%-9s %d runs: FIRED %.0f%%, ELIMINATED %.0f%%, CHAMPION %.0f%%, average record %.1f-%.1f. Wins by match:", d, n[d], 100 * e[d "FIRED"] / n[d], 100 * e[d "ELIMINATED"] / n[d], 100 * e[d "CHAMPION"] / n[d], w[d] / n[d], l[d] / n[d]
		for (i = 1; i <= 13; i++) if (g[d, i]) printf " %.0f", 100 * v[d, i] / g[d, i]
		print "%" } } }'
