extends RefCounted
## Your team and the settings, remembered beside the run in team.json. No screen here.

const SafeFile = preload("res://saving/safe_file.gd")

const FILE := "team.json"
const VERSION := 2  # 1 had no full_screen
const KEPT := ["name", "color", "keeps_log", "full_screen"]
const LONGEST := 13  # letters in a name: as many as the longest rival's
const LETTERS := "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -'."
const COLORS := ["2340c4", "0f7ea8", "0d8a72", "1c8a3c", "7a8c12", "d9a400", "d96c00", "c92a22", "8c1d40", "b83280", "6b3fc0", "5b6470"]

var name := ""  # "" until the team is made
var color: String = COLORS[0]
var keeps_log := true  # write the playtest log
var full_screen := false  # a computer's, not a window
var state := ""  # of the file, as it was found: "none", "good", "damaged", or "newer"


func load_file() -> void:
	var found := [FILE, SafeFile.backup(FILE)].map(func(file): return SafeFile.read(file, VERSION, "team"))
	state = "newer" if found.any(func(one): return one.state == "newer") else "none"
	if state == "newer":  # left alone: nothing is loaded from it or written over it
		return
	for i in 2:
		if found[i].state == "good" and found[i].version < 2:
			found[i].data.full_screen = false
		if found[i].state == "good" and state != "good" and _is_ours(found[i].data):
			for one in KEPT:
				set(one, found[i].data[one])
			state = "good"
		elif found[i].state != "none" and state != "good":
			SafeFile.move_aside([FILE, SafeFile.backup(FILE)][i])
			state = "damaged"


static func _is_ours(data: Dictionary) -> bool:
	return data.get("name") is String and clean(data.name) == data.name and data.get("color") is String and Color.html_is_valid(data.color) and data.get("keeps_log") is bool and data.get("full_screen") is bool


## Returns whether it was written.
func save() -> bool:
	return state != "newer" and SafeFile.write(FILE, VERSION, "team", JSON.stringify(KEPT.reduce(func(made, one): return made.merged({one: get(one)}), {})))


## What of these words can be a name: capitals our letters have, and not too many.
static func clean(words: String) -> String:
	var made := ""
	for letter in words.to_upper():
		if letter in LETTERS and not (letter == " " and (made == "" or made.ends_with(" "))):
			made += letter
	return made.left(LONGEST).strip_edges()
