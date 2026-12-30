extends RefCounted
## All the file work there is: a file of ours is {version, checksum, <key>: words}, with the good one before it beside it as "name.backup.json".
## A new one is written to "name.new.json", read back, and then swapped in, so a crash can't leave half of one. One that can't be read is moved
## aside, never deleted.

const FOLDER := "DRAFT_DRIVE_SAVE_FOLDER"  # an environment variable: save here instead (every test does)


static func folder() -> String:
	var other := OS.get_environment(FOLDER)
	return other if other else OS.get_user_data_dir()


static func path(file: String) -> String:
	return folder().path_join(file)


static func backup(file: String) -> String:
	return file.get_basename() + ".backup.json"


static func write(file: String, version: int, key: String, words: String) -> bool:
	var whole := JSON.stringify({"version": version, "checksum": words.sha256_text(), key: words}, "", false)
	var fresh := path(file.get_basename() + ".new.json")
	DirAccess.make_dir_recursive_absolute(folder())
	var made := FileAccess.open(fresh, FileAccess.WRITE)
	if made == null:
		return false
	made.store_string(whole)
	made.flush()
	var wrong := made.get_error()
	made.close()
	if wrong or FileAccess.get_file_as_string(fresh) != whole:
		return false
	if FileAccess.file_exists(path(file)) and DirAccess.rename_absolute(path(file), path(backup(file))):
		return false
	return not DirAccess.rename_absolute(fresh, path(file))


## {state: "none", "good", "damaged", or "newer", version, data (what the words hold, with whole numbers)}
static func read(file: String, newest: int, key: String) -> Dictionary:
	if not FileAccess.file_exists(path(file)):
		return {state = "none"}
	var json := JSON.new()  # unlike JSON.parse_string, it says nothing about a damaged one
	var whole: Dictionary = json.data if not json.parse(FileAccess.get_file_as_string(path(file))) and json.data is Dictionary else {}
	var given = whole.get("version")
	var version: int = int(given) if given is float or given is int else 0
	if version > newest:
		return {state = "newer"}
	var words = whole.get(key)
	if version < 1 or words is not String or words.sha256_text() != whole.get("checksum") or json.parse(words) or json.data is not Dictionary:
		return {state = "damaged"}
	return {state = "good", version = version, data = whole_numbers(json.data)}


## JSON gives every number back as a decimal. Our files hold only whole ones.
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


static func move_aside(file: String) -> void:
	var at := 1
	while FileAccess.file_exists(path("%s.damaged-%d.json" % [file.get_basename(), at])):
		at += 1
	DirAccess.rename_absolute(path(file), path("%s.damaged-%d.json" % [file.get_basename(), at]))
