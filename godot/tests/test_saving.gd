extends SceneTree
## The save file: everything is in it, exactly, and a damaged, half-written, missing, or newer one is handled.
##     DRAFT_DRIVE_SAVE_FOLDER=folder Godot --headless --path godot --script tests/test_saving.gd

const Season = preload("res://rules/season.gd")
const Profile = preload("res://saving/profile.gd")
const Log = preload("res://saving/playtest_log.gd")
const SavedRun = preload("res://saving/saved_run.gd")
const Match = preload("res://rules/match.gd")
const Shop = preload("res://rules/shop.gd")
const Dice = preload("res://rules/dice.gd")
const Any = preload("res://tests/any_season.gd")
const Teams = preload("res://rules/teams.gd")
const Player = preload("res://tests/season_player.gd")
const Rules = preload("res://rules/play_rules.gd")

## What each part keeps that isn't saved, and why that is safe. A new variable must be saved or explained here.
const NOT_SAVED := {
	"season": {"number": "saved as text", "shop": "saved by itself", "game": "saved by itself"},
	"shop": {"team": "the run's", "_dice": "saved as text", "_player_dice": "saved as text"},
	"match": {"rival": "the run's", "_teams": "saved as teams", "_undo": "saved as undo"},
	"team": {"team": "the run's", "dice": "saved as decks", "_offense": "worked out from the team", "_defense": "the same", "_cards": "the same", "copies": "the same", "hand_size": "the same"},
}

var checks := 0
var wrong := 0
var home := OS.get_environment(SavedRun.SafeFile.FOLDER)
var folders := 0


func same(got, wanted, about: String) -> void:
	checks += 1
	if got != wanted:
		wrong += 1
		print("WRONG %s: %s, not %s" % [about, str(got).left(300), str(wanted).left(300)])


func _initialize() -> void:
	if not home:
		print("WRONG: say where to save with ", SavedRun.SafeFile.FOLDER)
		return quit(1)
	nothing_left_out()
	whole_numbers()
	every_decision()
	broken_files()
	newer_versions()
	older_versions()
	before_small_upgrades()
	before_stats()
	before_stamina_percents()
	before_exact_stamina()
	before_challenge_cards()
	unknown_ids()
	team_and_settings()
	older_team()
	playtest_log()
	print("SAVING %d checks, wrong: %d" % [checks, wrong])
	quit(1 if wrong else 0)


func fresh_folder() -> void:
	folders += 1
	OS.set_environment(SavedRun.SafeFile.FOLDER, home.path_join("saving-%d" % folders))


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
	OS.set_environment(SavedRun.SafeFile.FOLDER, path("run.json"))  # a file, not a folder
	var done := kept.decide("kick" if kept.run.game.phase == Match.Phase.KICK else "nothing")
	same([kept.save(), kept.run != null], [SavedRun.FAILED, true], "a save that fails says so, and the run goes on")


func newer_versions() -> void:
	for file in ["run.json", "run.backup.json"]:
		var kept := playing()
		var newer := FileAccess.get_file_as_string(path(file)).replace("{\"version\":%d" % SavedRun.VERSION, "{\"version\":%d" % (SavedRun.VERSION + 1))
		write(file, newer)
		var before := files()
		var loaded := SavedRun.new()
		same([loaded.load_run(), loaded.run], ["newer", null], "a newer %s isn't loaded" % file)
		same([kept.save(), loaded.start(Season.begin("OWLS", "2340c4", "EASY", 8)), kept.quit()], [SavedRun.NEWER, SavedRun.NEWER, SavedRun.NEWER], "or written over, or deleted")
		same([files(), FileAccess.get_file_as_string(path(file)) == newer], [before, true], "nothing was touched")


## A save from before the prices of step 3 (version 1): what is no longer sold is renamed or gone, and the run goes on.
func older_versions() -> void:
	playing()
	var whole: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path("run.json")))
	var data: Dictionary = SavedRun.SafeFile.whole_numbers(JSON.parse_string(whole.run))
	data.team.defense_upgrades[1] = ["POWER", "STAMINA", "SCHEME", "STAMINA"]
	data.team.offense_upgrades[1] = ["STAMINA", "POWER"]
	data.shop.offers.PLAYBOOK[0] = {kind = "PLAIN CARD", name = "", side = "", family = 2, bought = false}
	data.shop.offers.PLAYBOOK[1] = {kind = "SPECIAL CARD", name = "GROWS", side = "", family = 1, bought = true}
	data.shop.offers.TEAM[1] = {kind = "UPGRADE", name = "STAMINA", side = "defense", family = 3, bought = false}
	as_version_4(data)
	whole.run = JSON.stringify(data)
	whole.checksum = whole.run.sha256_text()
	whole.version = 1
	write("run.json", JSON.stringify(whole))
	var loaded := SavedRun.new()
	same(loaded.load_run(), "loaded", "an older save")
	var team: Dictionary = loaded.run.team
	same([team.defense_upgrades[1], team.offense_upgrades[1]], [["POWER", "SCHEME"], ["STAMINA", "POWER"]], "a defender's stamina upgrades are gone, and nothing else")
	same(loaded.run.shop.offers.PLAYBOOK.slice(0, 2).map(func(one): return [one.kind, one.name, one.family, one.bought]), [["NEW CARD", "", 2, false], ["NEW CARD", "GROWS", 1, true]], "both kinds of card are new cards")
	same([loaded.run.shop.offers.TEAM[1].name, loaded.run.shop.why_not("TEAM", 1) in ["", "NOT ENOUGH AP"]], ["POWER", true], "what is no longer sold isn't on offer")
	same([loaded.save(), JSON.parse_string(FileAccess.get_file_as_string(path("run.json"))).version], ["", float(SavedRun.VERSION)], "saved as a new one")


## A save from before upgrades got smaller (version 2), in a shop and in a match: every number it holds stays, his biggest turnover
## upgrades are the new biggest, the rival is the one you were playing, and the run goes on.
func before_small_upgrades() -> void:
	for phase in ["match", "shop"]:
		var kept := playing()
		if phase == "shop":
			kept.run.game.phase = Match.Phase.OVER
			kept.run.game.score = [7, 0]
			kept.decide("finish_match")
		var whole: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path("run.json")))
		var data: Dictionary = SavedRun.SafeFile.whole_numbers(JSON.parse_string(whole.run))
		data.team.defense_upgrades[1] = ["TURNOVER", "TURNOVER 4", "POWER 4", "TURNOVER 4", "TURNOVER 2"]
		data.team.offense_upgrades[2] = ["POWER", "POWER 4"]
		data.team.offense[2] = 80  # a Transfer of then
		data.shop.offers.TEAM[1] = {kind = "UPGRADE", name = "TURNOVER 4", side = "defense", family = 3, bought = false}
		as_version_4(data)
		whole.run = JSON.stringify(data)
		whole.checksum = whole.run.sha256_text()
		whole.version = 2
		write("run.json", JSON.stringify(whole))
		var loaded := SavedRun.new()
		same(loaded.load_run(), "loaded", "a version 2 save in a " + phase)
		var run = loaded.run
		same([run.team.defense_upgrades[1], run.shop.offers.TEAM[1].name], [["TURNOVER", "TURNOVER 3", "POWER 4", "TURNOVER 3", "TURNOVER 2"], "TURNOVER 3"], "the sizes that are left")
		same([Match.usual(run.team, "offense", 2).power, run._rival.get("team", {}).get("offense")], [90, data._rival.get("team", {}).get("offense")], "his power, and the same rival")
		Player.play(run, func(_line): pass, Player.who("good"))
		same(run.phase == Season.Phase.OVER, true, "the run goes on to its end")


## A current save as version 6 wrote it: one Challenge at most, which was no card.
func as_version_6(data: Dictionary) -> void:
	for offer in data.shop.offers.PLAYBOOK:
		if offer.kind == "NEW CARD":
			offer.kind = "CHALLENGE" if offer.name == "CHALLENGE" else "NEW PLAY"
			offer.name = "" if offer.name == "CHALLENGE" else offer.name
	var ids: Array = data.team.cards.filter(func(card): return card.family < 0).map(func(card): return card.id)
	data.team.challenge = not ids.is_empty()
	data.team.cards = data.team.cards.filter(func(card): return card.family >= 0)
	if data.game:
		data.game._challenges = int(not ids.is_empty())
		for game in [data.game, data.game.undo]:
			if game:
				for pile in ["draw", "hand", "discard"]:
					game.teams[0][pile] = game.teams[0][pile].filter(func(id): return id not in ids)


## The team an older save should load with: everything it had, and a card for its Challenge.
func with_the_card(data: Dictionary) -> Dictionary:
	var team: Dictionary = data.team.duplicate(true)
	if team.challenge:
		team.cards.append({id = data.shop.next_card, family = -1, effect = "CHALLENGE", upgrades = []})
	team.erase("challenge")
	return team


## An older save's last play can still be undone, once its new Challenge card comes up.
func _undo_last(run: Season) -> void:
	var yours = run.game._teams[0]
	var card: Dictionary = yours.draw.filter(func(one): return one.family < 0)[0]
	same(run.game.can_challenge(), false, "it is in the deck")
	yours.draw.erase(card)
	yours.hand.append(card)
	var size: int = run.game._undo.teams[0].hand.size()
	same([run.game.can_challenge(), run.decide("play", [card.id]).why, run.game.hand().size(), run.game.piles().discard.map(func(one): return one.used).count(true)], [true, "", size, 1], "your last play can still be undone")


## Real saves from when Challenge was a button (version 6, in tests/old_saves): a shop that offers it, a shop of a run that owns it, and matches where it could be used
## on your last play, where that play had just lost the ball, and where it was used already.
func before_challenge_cards() -> void:
	for moment in ["shop", "owned", "ready", "ended", "used"]:
		fresh_folder()
		DirAccess.make_dir_recursive_absolute(SavedRun.folder())
		var text := FileAccess.get_file_as_string("res://tests/old_saves/run-6-%s.json" % moment)
		write("run.json", text)
		var whole: Dictionary = JSON.parse_string(text)
		var data: Dictionary = SavedRun.SafeFile.whole_numbers(JSON.parse_string(whole.run))
		var kept := SavedRun.new()
		same([whole.version, kept.load_run()], [6.0, "loaded"], "a version 6 save: " + moment)
		var run: Season = kept.run
		var id: int = data.shop.next_card
		same([run.team, run.shop.ap, run.history, run.shop.next_card], [with_the_card(data), data.shop.ap, data.history, id + int(moment != "shop")], "your team, with one Challenge card if it owned it")
		same(run.shop.offers.PLAYBOOK.map(func(one): return [one.kind, one.name, one.bought]), data.shop.offers.PLAYBOOK.map(func(one): return ["NEW CARD", "CHALLENGE", one.bought] if one.kind == "CHALLENGE" else ["NEW CARD" if one.kind == "NEW PLAY" else one.kind, one.name, one.bought]), "every offer")
		if moment == "shop":
			var at: int = range(data.shop.offers.PLAYBOOK.size()).filter(func(i): return data.shop.offers.PLAYBOOK[i].kind == "CHALLENGE")[0]
			var ap: int = run.shop.ap
			same([run.decide("buy", ["PLAYBOOK", at]).why, run.shop.ap, run.team.cards[-1]], ["", ap - 2, {id = id, family = -1, effect = "CHALLENGE", upgrades = []}], "its old offer is sold as a card")
		if run.game:
			var game = run.game
			var yours = game._teams[0]
			var old: Dictionary = data.game.teams[0]
			var ids := func(cards: Array): return cards.map(func(card): return card.id)
			same([game.score, game.clock, game.spot, game.down, game.to_go, yours.hand.map(func(card): return card.id), yours.offense_left, game._teams[1].remember().uses.size()],
				[data.game.score, data.game.clock, data.game.spot, data.game.down, data.game.to_go, old.hand, old.offense_left, data.game.teams[1].uses.size()], "the match stands where it stood")
			if moment == "used":
				same([ids.call(yours.draw), ids.call(yours.discard), game.piles().discard.filter(func(card): return card.used).map(func(card): return card.id)], [old.draw, [id] + old.discard, [id]], "used, it is in the discard pile")
				yours.new_drive()
				same([id in ids.call(yours.hand + yours.draw), ids.call(yours.discard)], [false, [id]], "and stays there")
			else:
				same([ids.call(yours.draw).filter(func(one): return one != id), id in ids.call(yours.draw), ids.call(yours.discard)], [old.draw, true, old.discard], "not used yet, it is in the deck")
				_undo_last(run)
				same([game.spot, game.down, game.to_go, game.ball], [data.game.undo.spot, data.game.undo.down, data.game.undo.to_go, 0], "as it was before that play")
		same([kept.save(), JSON.parse_string(FileAccess.get_file_as_string(path("run.json"))).version], ["", float(SavedRun.VERSION)], "saved as a new one")
		var loaded := SavedRun.new()
		loaded.load_run()
		same(JSON.stringify(loaded.run.to_save(), "", true) == JSON.stringify(run.to_save(), "", true), true, "which loads as the same run")
		Player.play(run, func(_line): pass, Player.who("good"))
		same(run.phase == Season.Phase.OVER, true, "the run goes on to its end")
	for harm in [func(data): data.shop.erase("next_card"), func(data): data.game.erase("_challenges"), func(data): data.team.erase("cards")]:
		fresh_folder()
		DirAccess.make_dir_recursive_absolute(SavedRun.folder())
		var whole: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://tests/old_saves/run-6-ready.json"))
		var data: Dictionary = SavedRun.SafeFile.whole_numbers(JSON.parse_string(whole.run))
		harm.call(data)
		whole.run = JSON.stringify(data)
		whole.checksum = whole.run.sha256_text()
		write("run.json", JSON.stringify(whole))
		same(SavedRun.new().load_run(), "damaged", "a version 6 save without a part")


## A current save as version 4 wrote it, for the tests of even older ones.
func as_version_4(data: Dictionary) -> void:
	as_version_6(data)
	var words := {60: "GOOD", 50: "NORMAL", 40: "BAD", 70: "GOOD"}
	for team in [data.team, data._rival.get("team", {})]:
		for side in ["offense_stamina", "defense_stamina"]:
			if team.has(side):
				team[side] = team[side].map(func(rating): return words[rating])
	for who in data.choices + data.shop.offers.TEAM.filter(func(one): return one.has("player")).map(func(one): return one.player):
		who.stamina = words[who.stamina]
	for game in [data.game, data.game.get("undo", {})]:
		if game:
			for kept in game.teams:
				kept.half_bars = kept.offense_left.map(func(left): return left / 120)
				kept.erase("offense_left")
				kept.erase("defense_left")
			for scheme in game._schemes:
				if scheme:
					scheme.merge({bars = 4, power = 50})
					scheme.erase("same")


## Real saves from before stamina was a percent (version 4, in tests/old_saves): in the draft, in a shop with a Transfer on offer, before a scheme, and in the
## middle of a drive that can be challenged, with tired players. Nothing else in them changes, and each run goes on to its end.
func before_stamina_percents() -> void:
	var ratings := {"GOOD": 60, "NORMAL": 50, "BAD": 40}
	for moment in ["draft", "shop", "scheme", "offense"]:
		for again in ([false, true] if moment == "offense" else [false]):  # and one whose rival used its scheme two drives in a row
			fresh_folder()
			DirAccess.make_dir_recursive_absolute(SavedRun.folder())
			var whole: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://tests/old_saves/run-4-%s.json" % moment))
			var data: Dictionary = SavedRun.SafeFile.whole_numbers(JSON.parse_string(whole.run))
			if again:
				data.game._schemes[1].merge({bars = 2, stops = 3}, true)
				whole.run = JSON.stringify(data)
				whole.checksum = whole.run.sha256_text()
			write("run.json", JSON.stringify(whole))
			var kept := SavedRun.new()
			same([whole.version, kept.load_run()], [4.0, "loaded"], "a version 4 save: " + moment)
			var run: Season = kept.run
			for side in ["offense", "defense"]:
				var wanted: Array = range(4).map(func(f): return ratings[data.team[side + "_stamina"][f]] + (10 if "%s %d" % [side, f] in data.shop.transfers else 0))
				same(run.team[side + "_stamina"], wanted, "ratings, and 10 more for a Transfer")
			same([run.team.offense, run.team.defense, run.team.cards, run.team.heads, run.team.assistants, run.team.offense_upgrades, run.team.defense_upgrades, run.shop.ap, run.history],
				[data.team.offense, data.team.defense, with_the_card(data).cards, data.team.heads, data.team.assistants, data.team.offense_upgrades, data.team.defense_upgrades, data.shop.ap, data.history], "everything else you had")
			same(run.choices.map(func(one): return one.stamina), data.choices.map(func(one): return ratings[one.stamina]), "the players on offer in the draft")
			for i in run.shop.offers.TEAM.size():
				if run.shop.offers.TEAM[i].has("player"):
					same(run.shop.offers.TEAM[i].player.stamina, ratings[data.shop.offers.TEAM[i].player.stamina] + 10, "a Transfer on offer")
			if run.game:
				same([run.game.score, run.game.clock, run.game.spot, run.game.down, run.game.to_go, run.game.stats().size()], [data.game.score, data.game.clock, data.game.spot, data.game.down, data.game.to_go, 7], "the match stands where it stood")
				for side in 2:
					same(run.game._teams[side].offense_left, data.game.teams[side].half_bars.map(func(half): return half * 120), "what the offense had left")
					same(run.game._teams[side].defense_left, [960, 960, 960, 960], "the defense starts rested")
			if moment == "offense":
				var scheme: Dictionary = run.game._schemes[1]
				same([scheme.family, scheme.stops, scheme.same, scheme.keys().size()], [data.game._schemes[1].family, 5 if again else data.game._schemes[1].stops, again, 4], "the rival's scheme goes on")
				_undo_last(run)
			same([kept.save(), JSON.parse_string(FileAccess.get_file_as_string(path("run.json"))).version], ["", float(SavedRun.VERSION)], "saved as a new one")
			var loaded := SavedRun.new()
			loaded.load_run()
			same(JSON.stringify(loaded.run.to_save(), "", true) == JSON.stringify(run.to_save(), "", true), true, "which loads as the same run")
			Player.play(run, func(_line): pass, Player.who("good"))
			same(run.phase == Season.Phase.OVER, true, "the run goes on to its end")
	# one that isn't a run at all is damaged, not a crash
	for harm in [func(data): data.erase("choices"), func(data): data.shop.erase("transfers")]:
		fresh_folder()
		DirAccess.make_dir_recursive_absolute(SavedRun.folder())
		var whole: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://tests/old_saves/run-4-shop.json"))
		var data: Dictionary = JSON.parse_string(whole.run)
		harm.call(data)
		whole.run = JSON.stringify(data)
		whole.checksum = whole.run.sha256_text()
		write("run.json", JSON.stringify(whole))
		same(SavedRun.new().load_run(), "damaged", "a version 4 save without a part")


## Real saves from when stamina was a percent and a leader paid as his drive ended (version 5, in tests/old_saves): a shop, the middle of a drive against a tired
## leader that can be challenged, and the middle of the rival's drive, with its punt to come. Everyone keeps his share, and nothing more is paid for plays already faced.
func before_exact_stamina() -> void:
	for moment in ["shop", "offense", "defense"]:
		fresh_folder()
		DirAccess.make_dir_recursive_absolute(SavedRun.folder())
		var text := FileAccess.get_file_as_string("res://tests/old_saves/run-5-%s.json" % moment)
		write("run.json", text)
		var whole: Dictionary = JSON.parse_string(text)
		var data: Dictionary = SavedRun.SafeFile.whole_numbers(JSON.parse_string(whole.run))
		var kept := SavedRun.new()
		same([whole.version, kept.load_run()], [5.0, "loaded"], "a version 5 save: " + moment)
		var run: Season = kept.run
		same([run.team, run.shop.ap, run.history], [with_the_card(data), data.shop.ap, data.history], "your team, AP, and record")
		if run.game:
			var game = run.game
			same([game.score, game.clock, game.spot, game.down, game.to_go], [data.game.score, data.game.clock, data.game.spot, data.game.down, data.game.to_go], "the match stands where it stood")
			var exactly := func(left): return roundi(left * 9.6)
			for side in 2:
				same([game._teams[side].offense_left, game._teams[side].defense_left], [data.game.teams[side].offense_left.map(exactly), data.game.teams[side].defense_left.map(exactly)], "everyone's share")
				if data.game._schemes[side]:
					var old: Dictionary = data.game._schemes[side]
					same(game._schemes[side], {family = old.family, stops = old.stops, same = old.same, helpers = old.helpers}, "the scheme goes on")
			if moment == "offense":
				var leader: int = data.game._schemes[1].family
				var left: int = game._teams[1].defense_left[leader]
				same(game.hand()[0].has("inside"), false, "a hand")
				_undo_last(run)
				same([game._teams[0].offense_left, game._teams[1].defense_left[leader]], [data.game.undo.teams[0].offense_left.map(exactly), left], "with what it took")
				run.decide("play", [game.hand()[0].id])
				same(game._teams[1].defense_left[leader] < left or game.half != data.game.half, true, "and the next one tires their leader")
			else:
				var before: Array = game._teams[0].defense_left.duplicate()
				var leader: int = data.game._schemes[0].family
				run.decide("kick")
				same(game._teams[0].defense_left, range(4).map(func(f): return before[f] if f == leader else mini(960, before[f] + 240)), "the drive ends, and its leader pays nothing more")
		same([kept.save(), JSON.parse_string(FileAccess.get_file_as_string(path("run.json"))).version], ["", float(SavedRun.VERSION)], "saved as a new one")
		var loaded := SavedRun.new()
		loaded.load_run()
		same(JSON.stringify(loaded.run.to_save(), "", true) == JSON.stringify(run.to_save(), "", true), true, "which loads as the same run")
		Player.play(run, func(_line): pass, Player.who("good"))
		same(run.phase == Season.Phase.OVER, true, "the run goes on to its end")


## A save that is whole but names something these rules don't have, or lacks a part.
func unknown_ids() -> void:
	var changes := {
		"coach": func(data): data.team.assistants.append("WATER BOY"), "perk": func(data): data.team.offense_perks[0] = "SPARK PLUG", "card": func(data): data.team.cards[0].effect = "DRAWS", "special card": func(data): data.team.cards[0].effect = "CHALLENGE", "play": func(data): data.team.cards[0].family = -1,
		"upgrade": func(data): data.team.offense_upgrades[1].append("SPEED"), "offer": func(data): data.shop.offers.TEAM[0].kind = "SPONSOR", "difficulty": func(data): data.difficulty = "LEGEND",
		"part": func(data): data.erase("history"), "match": func(data): data.game.erase("score"), "nothing": func(_data): pass,
	}
	for name in changes:
		playing()
		var whole: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path("run.json")))
		var data: Dictionary = SavedRun.SafeFile.whole_numbers(JSON.parse_string(whole.run))
		changes[name].call(data)
		whole.run = JSON.stringify(data)
		whole.checksum = whole.run.sha256_text()
		write("run.json", JSON.stringify(whole))
		DirAccess.remove_absolute(path("run.backup.json"))
		same(SavedRun.new().load_run(), "loaded" if name == "nothing" else "damaged", "a save with an unknown " + name)


## A save from before stats were counted (version 3), in a match that can be challenged and in a shop: it counts from here, and goes on as the run it was.
func before_stats() -> void:
	for phase in ["match", "shop"]:
		var kept := playing(90, 5)
		if phase == "shop":
			kept.run.game.phase = Match.Phase.OVER
			kept.run.game.score = [7, 0]
			kept.decide("finish_match")
		var whole: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path("run.json")))
		var data: Dictionary = SavedRun.SafeFile.whole_numbers(JSON.parse_string(whole.run))
		same(data.has("news") and data.has("last") and (phase == "shop" or data.game.has("_counts")), true, "a version 4 save has them")
		data.erase("news")
		data.erase("last")
		data.game.erase("_counts")
		if data.game.get("undo"):
			data.game.undo.erase("_counts")
		as_version_4(data)
		whole.run = JSON.stringify(data)
		whole.checksum = whole.run.sha256_text()
		whole.version = 3
		write("run.json", JSON.stringify(whole))
		var loaded := SavedRun.new()
		same(loaded.load_run(), "loaded", "a version 3 save in a " + phase)
		if phase == "match":
			same(loaded.run.game.stats().map(func(one): return one.slice(1)), range(7).map(func(_i): return [0, 0]), "nothing is counted yet")
		for run in [kept.run, loaded.run]:
			run.last = {}
			if run.game:
				for team in run.game._teams:  # an older save knows no tired defenders, and only half bars
					team.rest()
				run.game._counts = [[0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0]]
				run.game._undo = {}
		var dice := [Dice.new("on", 1), Dice.new("on", 1)]
		for step in 60:
			for i in 2:
				var run = [kept.run, loaded.run][i]
				if run.phase != Season.Phase.OVER:
					run.decide.callv(Any.pick(run, dice[i]))
		same(words_of(loaded.run), words_of(kept.run), "it goes on as the same run")


func team_and_settings() -> void:
	fresh_folder()
	var mine := Profile.new()
	mine.load_file()
	same([mine.state, mine.name, mine.keeps_log], ["none", "", true], "the first time")
	mine.name = "RIVER RATS"
	mine.color = "d9a400"
	mine.keeps_log = false
	mine.full_screen = true
	same([mine.save(), files()], [true, ["team.json"]], "saved")
	var again := Profile.new()
	again.load_file()
	same([again.state, again.name, again.color, again.keeps_log, again.full_screen], ["good", "RIVER RATS", "d9a400", false, true], "remembered")
	again.name = "OWLS"
	same([again.save(), files()], [true, ["team.backup.json", "team.json"]], "with the one before it")
	for damage in ["", "junk", FileAccess.get_file_as_string(path("team.json")).left(40), FileAccess.get_file_as_string(path("team.json")).replace("OWLS", "OWLZ")]:
		write("team.json", damage)
		var other := Profile.new()
		other.load_file()
		same([other.name, FileAccess.file_exists(path("team.json"))], ["RIVER RATS", false], "a damaged one falls back on the one before it")
		same(files().filter(func(file): return "damaged" in file).size() > 0, true, "and is kept")
		DirAccess.rename_absolute(path("team.damaged-1.json"), path("team.json"))
	write("team.json", "junk")
	write("team.backup.json", "junk")
	var lost := Profile.new()
	lost.load_file()
	same([lost.state, lost.name], ["damaged", ""], "both damaged")
	lost.name = "OWLS"
	same(lost.save(), true, "it starts over")
	var newer := FileAccess.get_file_as_string(path("team.json")).replace("{\"version\":%d" % Profile.VERSION, "{\"version\":%d" % (Profile.VERSION + 1))
	write("team.json", newer)
	var old := Profile.new()
	old.load_file()
	same([old.state, old.save(), FileAccess.get_file_as_string(path("team.json")) == newer], ["newer", false, true], "a newer one is left alone")
	for one in [["owls", "OWLS"], ["  a   b ", "A B"], ["R\u00c9NE<3", "RNE3"], ["ABCDEFGHIJKLMNOP", "ABCDEFGHIJKLM"], ["!!", ""]]:
		same(Profile.clean(one[0]), one[1], "a name from " + one[0])
	same(Profile.COLORS.all(func(one): return Color.html_is_valid(one)), true, "colors")


## A team.json from before FULL SCREEN (version 1) is a good one: the team stays, and the game starts in a window.
func older_team() -> void:
	for file in ["team.json", "team.backup.json"]:
		fresh_folder()
		SavedRun.SafeFile.write(file, 1, "team", JSON.stringify({name = "OWLS", color = "1c8a3c", keeps_log = false}))
		var old := Profile.new()
		old.load_file()
		same([old.name, old.color, old.keeps_log, old.full_screen], ["OWLS", "1c8a3c", false, false], "an older " + file)
		if file == "team.json":
			same([old.state, files()], ["good", ["team.json"]], "it isn't called damaged")
		old.full_screen = true
		same(old.save(), true, "it is saved again")
		var again := Profile.new()
		again.load_file()
		same([again.state, again.name, again.full_screen], ["good", "OWLS", true], "as a new one")
	fresh_folder()
	SavedRun.SafeFile.write("team.json", Profile.VERSION, "team", JSON.stringify({name = "OWLS", color = "1c8a3c", keeps_log = false}))
	var broken := Profile.new()
	broken.load_file()
	same(broken.state, "damaged", "a new one can't be without it")


## The same run with the log on, off, and impossible to write is the same run. What it holds is only what a person saw.
func playtest_log() -> void:
	var ended := []
	var written := ""
	for how in ["on", "off", "blocked"]:
		fresh_folder()
		var kept := SavedRun.new()
		kept.start(Season.begin("SECRET OWLS", "2340c4", "EASY", 77))
		if how == "blocked":
			write("playtest", "a file where the folder should be")
		var log := Log.new()
		log.on = how != "off"
		log.start(kept.run, [1280, 720])
		var dice := Dice.new("log", 1)
		var all := []
		while kept.run.phase != Season.Phase.OVER:
			var choice := Any.pick(kept.run, dice)
			var before := log.before(kept.run, choice[0], choice[1])
			var done := kept.decide(choice[0], choice[1])
			if not done.why:
				log.seconds += 1.25
				log.after(kept.run, choice[0], before, done.events)
				all.append(words_of(kept.run).hash())
		ended.append(all)
		if how == "on":
			written = FileAccess.get_file_as_string(path("playtest/run-77.jsonl"))
		else:
			same(FileAccess.file_exists(path("playtest/run-77.jsonl")), false, "no log when it is " + how)
	same([ended[1] == ended[0], ended[2] == ended[0], ended[0].size() > 60], [true, true, true], "the log changes nothing")
	var lines := Array(written.strip_edges().split("\n")).map(func(one): return JSON.parse_string(one))
	var kinds := {}
	for one in lines:
		kinds[one.what if one else "not a line"] = true
	same(["run", "pick_heads", "draft", "offers", "buy", "next_day", "leave_shop", "call_toss", "play", "choose_scheme", "finish_match", "the end"].filter(func(what): return not kinds.has(what)), [], "every kind of line")
	same([kinds.has("not a line"), lines[0].number, lines[0].difficulty, lines[0].window], [false, "77", "EASY", [1280.0, 720.0]], "the first line")
	for word in ["SECRET OWLS", "2340c4", "/Users", "/home", "user://", "res://", OS.get_environment("USER"), Time.get_date_string_from_system(), "_schemes", "\"stops\"", "defense\":[", "against", "\"low\"", "\"high\""]:
		same(word != "" and word in written, false, "nothing about you, the computer, or the rival's secrets: " + word)
	var known := {}
	for one in lines:
		for event in one.get("events", []):
			known.merge(event)
			if event.side == 0:
				same(event.has("matchup"), false, "your play never says how it went against their scheme")
	same(known.keys().filter(func(key): return key not in Log.PLAY), [], "an event's fields")
