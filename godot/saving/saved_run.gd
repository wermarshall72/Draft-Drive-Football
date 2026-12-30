extends RefCounted
## The one active run on disk, and all the file work there is. A screen makes every decision through decide() here, so each is saved.
##
## run.json is {version, checksum, run}; run.backup.json is the good save before it. A new save is written to run.new.json and then
## swapped in, so a crash can't leave half of one.

const Season = preload("res://rules/season.gd")

const VERSION := 3  # a change to what is saved adds 1, and a step here that brings an older save up to it
const FOLDER := "DRAFT_DRIVE_SAVE_FOLDER"  # an environment variable: save here instead (every test does)
const FILES := ["run.json", "run.backup.json"]
const NEW := "run.new.json"
const NEWER := "THIS SAVE IS FROM A NEWER VERSION OF THE GAME"
const FAILED := "THE GAME COULDN'T BE SAVED"
const LARGEST := 1 << 53  # past this JSON rounds a whole number

var run: Season = null


static func folder() -> String:
	var other := OS.get_environment(FOLDER)
	return other if other else OS.get_user_data_dir()


static func _path(file: String) -> String:
	return folder().path_join(file)


# -- the run ---------------------------------------------------------------------------------


## A new run in place of any there was. Returns what went wrong, or "".
func start(season: Season) -> String:
	var problem := _clear()
	if problem:
		return problem
	run = season
	return save()


## "loaded", "none", "damaged" (nothing could be loaded; the files were moved aside), or "newer" (left alone).
func load_run() -> String:
	run = null
	var found := FILES.map(_read)
	if found.any(func(one): return one.state == "newer"):
		return "newer"
	for i in FILES.size():
		if found[i].state == "good" and run == null:
			run = found[i].run
		elif found[i].state == "damaged":
			_move_aside(FILES[i])
	return "loaded" if run else "damaged" if found.any(func(one): return one.state == "damaged") else "none"


## The run's decide(), then the save. "problem" is what went wrong with the file, or "".
func decide(what: String, with := []) -> Dictionary:
	var done: Dictionary = run.decide(what, with)
	done.problem = "" if done.why else _clear() if run.phase == Season.Phase.OVER else save()
	return done


func quit() -> String:
	run = null
	return _clear()


# -- files -----------------------------------------------------------------------------------


func save() -> String:
	if FILES.any(func(file): return _version(file) > VERSION):
		return NEWER
	var words := JSON.stringify(run.to_save(), "", false)
	var whole := JSON.stringify({version = VERSION, checksum = words.sha256_text(), run = words}, "", false)
	DirAccess.make_dir_recursive_absolute(folder())
	var file := FileAccess.open(_path(NEW), FileAccess.WRITE)
	if file == null:
		return FAILED
	file.store_string(whole)
	file.flush()
	var wrong := file.get_error()
	file.close()
	if wrong or FileAccess.get_file_as_string(_path(NEW)) != whole:
		return FAILED
	if FileAccess.file_exists(_path(FILES[0])) and DirAccess.rename_absolute(_path(FILES[0]), _path(FILES[1])):
		return FAILED
	return FAILED if DirAccess.rename_absolute(_path(NEW), _path(FILES[0])) else ""


## {} unless the file holds a JSON object.
static func _open(file: String) -> Dictionary:
	var json := JSON.new()  # unlike JSON.parse_string, it says nothing about a damaged one
	if not FileAccess.file_exists(_path(file)) or json.parse(FileAccess.get_file_as_string(_path(file))) or json.data is not Dictionary:
		return {}
	return json.data


static func _version(file: String) -> int:
	var version = _open(file).get("version")
	return int(version) if version is float or version is int else 0


## {state: "none", "good", "damaged", or "newer", run}
static func _read(file: String) -> Dictionary:
	if not FileAccess.file_exists(_path(file)):
		return {state = "none"}
	var whole := _open(file)
	if _version(file) > VERSION:
		return {state = "newer"}
	var words = whole.get("run")
	var json := JSON.new()
	if _version(file) < 1 or words is not String or words.sha256_text() != whole.get("checksum") or json.parse(words) or json.data is not Dictionary:
		return {state = "damaged"}
	var data: Dictionary = whole_numbers(json.data)
	if _version(file) < 3 and not _has_items(data):
		return {state = "damaged"}
	if _version(file) < 2:
		_to_2(data)
	if _version(file) < 3:
		_to_3(data)
	var made := Season.from_save(data)
	return {state = "good", run = made} if made else {state = "damaged"}


## Whether an older save has the parts that the steps below change. If not, it isn't a run at all.
static func _has_items(data: Dictionary) -> bool:
	var upgrades = data.team.get("defense_upgrades") if data.get("team") is Dictionary else null
	var offers = data.shop.get("offers") if data.get("shop") is Dictionary else null
	return upgrades is Array and offers is Dictionary and offers.values().all(func(one): return one is Array)


## Version 2: defenders' stamina upgrades are gone, and plain and special cards are one kind, NEW PLAY.
static func _to_2(data: Dictionary) -> void:
	for one in data.team.defense_upgrades:
		while "STAMINA" in one:
			one.erase("STAMINA")
	for offer in data.shop.offers.values().reduce(func(all, more): return all + more, []):
		if offer.kind in ["PLAIN CARD", "SPECIAL CARD"]:
			offer.kind = "NEW PLAY"
		elif offer.kind == "UPGRADE" and offer.side == "defense" and offer.name == "STAMINA":
			offer.name = "POWER"


## Version 3: turnover upgrades have three sizes, not four. The biggest became the new biggest.
static func _to_3(data: Dictionary) -> void:
	for one in data.team.defense_upgrades:
		for i in one.size():
			one[i] = "TURNOVER 3" if one[i] == "TURNOVER 4" else one[i]
	for offer in data.shop.offers.values().reduce(func(all, more): return all + more, []):
		if offer.name == "TURNOVER 4":
			offer.name = "TURNOVER 3"


## JSON gives every number back as a decimal. A save holds only whole ones.
static func whole_numbers(value):
	if value is float:
		return int(value)
	if value is Array:
		return value.map(whole_numbers)
	if value is Dictionary:
		var made := {}
		for key in value:
			made[key] = whole_numbers(value[key])
		return made
	return value


## A file that can't be loaded is kept under another name, never deleted.
static func _move_aside(file: String) -> void:
	var at := 1
	while FileAccess.file_exists(_path("%s.damaged-%d.json" % [file.get_basename(), at])):
		at += 1
	DirAccess.rename_absolute(_path(file), _path("%s.damaged-%d.json" % [file.get_basename(), at]))


## The run is over: its files go. A newer version's never do, and a damaged one is only moved aside.
static func _clear() -> String:
	var found := FILES.map(_read)
	if found.any(func(one): return one.state == "newer"):
		return NEWER
	for i in FILES.size():
		if found[i].state == "good":
			DirAccess.remove_absolute(_path(FILES[i]))
		elif found[i].state == "damaged":
			_move_aside(FILES[i])
	return ""
