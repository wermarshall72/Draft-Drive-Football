extends RefCounted
## One real moment for all three looks: the BALANCED team, 2nd & 6 after a 4-yard Short Pass, read by the real rules.

const Rules = preload("res://looks/old_play_rules.gd")


static func moment() -> Dictionary:
	var now := {spot = 42, clock = 312, last_play = Rules.SHORT_PASS, uses = 0, copies = 2}
	var scheme := Rules.read_scheme(Rules.INSIDE_RUN, false, 0)
	var hand := []
	for card in [[Rules.INSIDE_RUN, "WEAR DOWN", 40, 8], [Rules.OUTSIDE_RUN, "SWITCH", 60, 8], [Rules.SHORT_PASS, "", 30, 6], [Rules.DEEP_PASS, "RED ZONE", 70, 8]]:
		hand.append(Rules.read_card(card[0], card[1], now, 50, card[2], card[3], scheme))
	return {you = "OWLS", rival = "TREMORS", score = [7, 3], down = 2, to_go = 6, half = "1ST HALF", clock = "5:12", spot = 42, hand = hand}
