extends SceneTree
## The save file: everything is in it, exactly, and a damaged, half-written, missing, or newer one is handled.
##     DRAFT_DRIVE_SAVE_FOLDER=folder Godot --headless --path godot --script tests/test_saving.gd

const Season = preload("res://rules/season.gd")
const SavedRun = preload("res://saving/saved_run.gd")
const Match = preload("res://rules/match.gd")
const Shop = preload("res://rules/shop.gd")
const Dice = preload("res://rules/dice.gd")
const Any = preload("res://tests/any_season.gd")

## What each part keeps that isn't saved, and why that is safe. A new variable must be saved or explained here.
const NOT_SAVED := {
	"season": {"number": "saved as text", "shop": "saved by itself", "game": "saved by itself"},
	"shop": {"team": "the run's", "_dice": "saved as text", "_player_dice": "saved as text"},
	"match": {"rival": "the run's", "_teams": "saved as teams", "_undo": "saved as undo"},
	"team": {"team": "the run's", "dice": "saved as decks", "_offense": "worked out from the team", "_defense": "the same", "_cards": "the same", "copies": "the same", "hand_size": "the same"},
}

var checks := 0
var wrong := 0
var home := OS.get_environment(SavedRun.FOLDER)
var folders := 0


func same(got, wanted, about: String) -> void:
	checks += 1
	if got != wanted:
		wrong += 1
		print("WRONG %s: %s, not %s" % [about, str(got).left(300), str(wanted).left(300)])


func _initialize() -> void:
	if not home:
		print("WRONG: say where to save with ", SavedRun.FOLDER)
		return quit(1)
	nothing_left_out()
	whole_numbers()
	every_decision()
	broken_files()
	newer_versions()
	unknown_ids()
	print("SAVING %d checks, wrong: %d" % [checks, wrong])
	quit(1 if wrong else 0)


func fresh_folder() -> void:
	folders += 1
	OS.set_environment(SavedRun.FOLDER, home.path_join("saving-%d" % folders))


func path(file: String) -> String:
	return SavedRun.folder().path_join(file)


func write(file: String, words: String) -> void:
	var made := FileAccess.open(path(file), FileAccess.WRITE)
	made.store_string(words)
	made.close()


func files() -> Array:
	var all := Array(DirAccess.get_files_at(SavedRun.folder()))
	all.sort()
	return all


func words_of(run) -> String:
	return JSON.stringify(run.to_save())


## A run in the middle of a match, "steps" decisions in, saved after each.
func playing(steps := 60, number := 3) -> SavedRun:
	fresh_folder()
	var kept := SavedRun.new()
	same(kept.start(Season.begin("OWLS", "2340c4", "STANDARD", number)), "", "a new run is saved")
	var dice := Dice.new("saving", number)
	var made := 0
	while made < steps or kept.run.phase != Season.Phase.MATCH:
		var choice := Any.pick(kept.run, dice)
		made += int(kept.decide(choice[0], choice[1]).why == "")
	return kept


func nothing_left_out() -> void:
	var run: Season = playing().run
	for one in [["season", run, Season.SAVED], ["shop", run.shop, Shop.SAVED], ["match", run.game, Match.SAVED + Match.STREAMS], ["team", run.game._teams[0], Match.Team.KEPT]]:
		var all: Array = one[1].get_property_list().filter(func(what): return what.usage & PROPERTY_USAGE_SCRIPT_VARIABLE).map(func(what): return what.name)
		same(all.filter(func(name): return name not in one[2] and not NOT_SAVED[one[0]].has(name)), [], "every variable of the %s is saved or explained" % one[0])
	same(Match.UNDONE.all(func(name): return name in Match.SAVED or name == "_rival_seen"), true, "and what a Challenge undoes")


func whole_numbers() -> void:
	# a stream's state is far past what JSON can hold as a number
	var dice := Dice.new("plays", 1)
	dice.roll()
	same(int(JSON.parse_string(JSON.stringify(dice._rng.state))) == dice._rng.state, false, "JSON does round it")
	for i in 200:
		var other := Dice.new()
		other.from_text(JSON.parse_string(JSON.stringify([dice.to_text()]))[0])
		same([other._rng.state, other.roll(), other.gauss(5, 2), other.between(1, 999999)], [dice._rng.state, dice.roll(), dice.gauss(5, 2), dice.between(1, 999999)], "a stream goes on exactly")
	var run: Season = Season.begin("OWLS", "2340c4", "HARD", 9007199254740993)
	fresh_folder()
	var kept := SavedRun.new()
	kept.start(run)
	kept.load_run()
	same([kept.run.number, kept.run.number is int], [9007199254740993, true], "a very large run number")
	run = playing(90, 5).run
	_plain(run.to_save(), "run")
	var loaded := SavedRun.new()
	loaded.load_run()
	same(_kinds(loaded.run.to_save()), _kinds(run.to_save()), "whole numbers are whole again")
	var file := FileAccess.get_file_as_string(path("run.json"))
	for word in ["/Users", "/home", "\\\\Users", "res://", "user://", OS.get_environment("USER"), Time.get_date_string_from_system()]:
		same(word != "" and word in file, false, "nothing about the computer: " + word)


## Nothing in a save may be a decimal, or a whole number JSON would round.
func _plain(what, where: String) -> void:
	if what is Dictionary:
		for key in what: _plain(what[key], "%s.%s" % [where, key])
	elif what is Array:
		for i in what.size(): _plain(what[i], "%s.%d" % [where, i])
	elif not (what is String or what is StringName or what is bool or what is int and absi(what) < SavedRun.LARGEST):
		same(what, "a word or a whole number", where)


func _kinds(what) -> Array:
	var all := []
	if what is Dictionary:
		for key in what: all.append([str(key), _kinds(what[key])])
		all.sort_custom(func(a, b): return a[0] < b[0])
	elif what is Array:
		all = what.map(_kinds)
	else:
		all = [typeof(what) if what is not StringName else TYPE_STRING]
	return all


## After every decision the file is the run as it is, and the backup the one before; nothing refused is saved; an ended or quit run is gone.
func every_decision() -> void:
	for number in 3:
		fresh_folder()
		var kept := SavedRun.new()
		kept.start(Season.begin("OWLS", "2340c4", "HARD", number))
		same(files(), ["run.json"], "one file at first")
		var dice := Dice.new("every", number)
		var before := FileAccess.get_file_as_string(path("run.json"))
		while kept.run.phase != Season.Phase.OVER:
			var choice := Any.pick(kept.run, dice)
			var done := kept.decide(choice[0], choice[1])
			same(done.problem, "", "no trouble saving")
			if kept.run.phase == Season.Phase.OVER:
				break
			var now := FileAccess.get_file_as_string(path("run.json"))
			if done.why:
				same(now == before, true, "a refused decision saves nothing")
			else:
				same([now != before, FileAccess.get_file_as_string(path("run.backup.json")) == before], [true, true], "saved after " + choice[0])
				same(JSON.stringify(JSON.parse_string(JSON.parse_string(now).run), "", true) == JSON.stringify(JSON.parse_string(words_of(kept.run)), "", true), true, "all of it")
			before = now
		same([files(), SavedRun.new().load_run()], [[], "none"], "an ended run is deleted")
	var kept := playing()
	kept.quit()
	same([files(), kept.run], [[], null], "and so is one you quit")
	kept = playing()
	kept.start(Season.begin("OWLS", "2340c4", "EASY", 8))
	same([files(), kept.run.number], [["run.json"], 8], "a new run replaces the old one, and its backup")


func broken_files() -> void:
	var good := ""
	var half := func(words: String): return words.left(words.length() / 2)
	var flipped := func(words: String): return words.replace("STANDARD", "STANDARF")
	for harm in [half, flipped, func(_words): return "", func(_words): return "not a save", func(_words): return "[1, 2]", func(_words): return "{\"version\": 1}", func(_words): return "{\"version\": \"x\", \"run\": 5}"]:
		var kept := playing()
		good = FileAccess.get_file_as_string(path("run.json"))
		var backup := FileAccess.get_file_as_string(path("run.backup.json"))
		var harmed: String = harm.call(good)
		write("run.json", harmed)
		var loaded := SavedRun.new()
		same(loaded.load_run(), "loaded", "a damaged save falls back to the backup")
		same(JSON.parse_string(JSON.parse_string(backup).run) == JSON.parse_string(words_of(loaded.run)), true, "which is the decision before")
		same([files(), FileAccess.get_file_as_string(path("run.damaged-1.json"))], [["run.backup.json", "run.damaged-1.json"], harmed], "it is moved aside, not deleted")
		same([loaded.save(), files()], ["", ["run.backup.json", "run.damaged-1.json", "run.json"]], "and play goes on")
		same(FileAccess.get_file_as_string(path("run.backup.json")), backup, "with the good backup still there")
		write("run.json", harmed)
		write("run.backup.json", harmed)
		same([SavedRun.new().load_run(), files()], ["damaged", ["run.backup.damaged-1.json", "run.damaged-1.json", "run.damaged-2.json"]], "both damaged")
	# a crash: half a new file, or the moment between the two swaps
	var kept := playing()
	write("run.new.json", half.call(FileAccess.get_file_as_string(path("run.json"))))
	var loaded := SavedRun.new()
	same([loaded.load_run(), words_of(loaded.run) == words_of(kept.run)], ["loaded", true], "a half-written new file is never read")
	DirAccess.remove_absolute(path("run.json"))
	same([loaded.load_run(), loaded.save(), files()], ["loaded", "", ["run.backup.json", "run.json"]], "only the backup is left")
	fresh_folder()
	same(SavedRun.new().load_run(), "none", "no save at all")
	# a damaged save is not lost when a new run starts
	kept = playing()
	write("run.json", "junk")
	SavedRun.new().start(Season.begin("OWLS", "2340c4", "EASY", 8))
	same(files(), ["run.damaged-1.json", "run.json"], "a new run beside a damaged save")
	# a folder that can't be written to
	kept = playing()
	OS.set_environment(SavedRun.FOLDER, path("run.json"))  # a file, not a folder
	var done := kept.decide("kick" if kept.run.game.phase == Match.Phase.KICK else "nothing")
	same([kept.save(), kept.run != null], [SavedRun.FAILED, true], "a save that fails says so, and the run goes on")


func newer_versions() -> void:
	for file in ["run.json", "run.backup.json"]:
		var kept := playing()
		var newer := FileAccess.get_file_as_string(path(file)).replace("{\"version\":1", "{\"version\":2")
		write(file, newer)
		var before := files()
		var loaded := SavedRun.new()
		same([loaded.load_run(), loaded.run], ["newer", null], "a newer %s isn't loaded" % file)
		same([kept.save(), loaded.start(Season.begin("OWLS", "2340c4", "EASY", 8)), kept.quit()], [SavedRun.NEWER, SavedRun.NEWER, SavedRun.NEWER], "or written over, or deleted")
		same([files(), FileAccess.get_file_as_string(path(file)) == newer], [before, true], "nothing was touched")


## A save that is whole but names something these rules don't have, or lacks a part.
func unknown_ids() -> void:
	var changes := {
		"coach": func(data): data.team.assistants.append("WATER BOY"), "perk": func(data): data.team.offense_perks[0] = "SPARK PLUG", "card": func(data): data.team.cards[0].effect = "DRAWS",
		"upgrade": func(data): data.team.offense_upgrades[1].append("SPEED"), "offer": func(data): data.shop.offers.TEAM[0].kind = "SPONSOR", "difficulty": func(data): data.difficulty = "LEGEND",
		"part": func(data): data.erase("history"), "match": func(data): data.game.erase("score"), "nothing": func(_data): pass,
	}
	for name in changes:
		playing()
		var whole: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path("run.json")))
		var data: Dictionary = SavedRun.whole_numbers(JSON.parse_string(whole.run))
		changes[name].call(data)
		whole.run = JSON.stringify(data)
		whole.checksum = whole.run.sha256_text()
		whole.version = 1
		write("run.json", JSON.stringify(whole))
		DirAccess.remove_absolute(path("run.backup.json"))
		same(SavedRun.new().load_run(), "loaded" if name == "nothing" else "damaged", "a save with an unknown " + name)
