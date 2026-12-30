extends RefCounted
## STAND-INS for the screens without an approved look: plain words and buttons (plain.gd) that do everything they need to. Each is a class of its
## own, so the real one can take its place in game.gd's PAGES.

const Plain = preload("res://screens/plain.gd")
const Parts = preload("res://parts/screen_parts.gd")
const Profile = preload("res://saving/profile.gd")
const Rules = preload("res://rules/play_rules.gd")
const LEVELS := ["EASY", "STANDARD", "HARD"]


class Menu extends Plain:
	func heading() -> Array:
		return ["DRAFT DRIVE FOOTBALL", "PICK A TEAM, WIN 10 WEEKS, TAKE THE PLAYOFFS"]

	func columns() -> Array:
		var notes: Array = host.notes.map(func(words): return _words(words, Parts.TIRED))
		var going: Array = [{id = ["continue"], text = "CONTINUE", gold = true}, _words(host.about_run()), {space = 14}] if host.saved.run else []
		return [notes + going + [_words("NEW RUN", Parts.GOLD, 26)] + LEVELS.map(func(level): return {id = ["new", level], text = level}),
			[_words("YOUR TEAM", Parts.GOLD, 26), {id = ["team"], text = host.profile.name, color = Color(host.profile.color)}, {space = 14}] + _settings() + [{space = 14}, {id = ["quit"], text = "QUIT"}]]

	func press(id: Array) -> void:
		match id[0] if id else "":
			"continue": host.resume()
			"new":
				if host.saved.run:
					host.open("ask", {title = "START A NEW RUN?", text = "YOUR SAVED RUN WILL BE GONE. " + host.about_run(), yes = "START A NEW RUN", no = "KEEP MY RUN", then = host.new_run.bind(id[1])})
				else:
					host.new_run(id[1])
			"team": host.open("team")
			"log": host.switch_log()
			"quit": host.leave()


class Team extends Plain:
	var field := LineEdit.new()
	var words := ""
	var color := ""

	func _init() -> void:
		super()
		field.max_length = Profile.LONGEST
		field.mouse_filter = MOUSE_FILTER_IGNORE
		field.add_theme_font_override("font", Kit.HEAVY)
		field.add_theme_font_size_override("font_size", 40)
		field.text_changed.connect(_typed)
		field.text_submitted.connect(func(_words): field.release_focus())
		add_child(field)

	func pausable() -> bool:
		return false

	func heading() -> Array:
		return ["YOUR TEAM", "ITS NAME AND ITS COLOR"]

	func columns() -> Array:
		if not color:
			words = host.profile.name
			color = host.profile.color
			field.text = words
		var third := func(from: int): return range(from, 12, 3).map(func(i): return {id = ["color", Profile.COLORS[i]], text = "", color = Color(Profile.COLORS[i]), on = Profile.COLORS[i] == color})
		return [[_words("NAME", Parts.GOLD, 26), {id = ["name"], text = "", color = Color("171b1f")}, _words("PRESS IT AND TYPE. UP TO %d LETTERS." % Profile.LONGEST)]] + [0, 1, 2].map(third)

	func look() -> void:
		super()
		for one in placed:
			if one.get("id") == ["name"]:
				field.position = one.rect.position + Vector2(8, 4)
				field.size = one.rect.size - Vector2(16, 8)

	func foot() -> Dictionary:
		return {id = ["done"], text = "DONE" if Profile.clean(words) else "TYPE A NAME", gold = true, off = not Profile.clean(words)}

	func _typed(now: String) -> void:
		words = now
		refresh()

	func paint_top(p: Parts) -> void:
		p.helmet(Rect2(p.safe.position + Vector2(20, 300), Vector2(260, 220)), Color(color))

	func press(id: Array) -> void:
		if id and id[0] == "name":
			field.grab_focus()
			field.edit()
			return
		field.release_focus()
		if id and id[0] == "color":
			color = id[1]
			refresh()
		elif id == ["done"]:
			host.set_team(Profile.clean(words), color)

	func escape() -> void:
		if host.profile.name:
			host.close()


class Ask extends Plain:  # {title, text, yes, no, then}
	func pausable() -> bool:
		return false

	func escape() -> void:
		host.close()

	func heading() -> Array:
		return [with.title, ""]

	func columns() -> Array:
		return [[_words(with.text, Color.WHITE, 26), {space = 20}, {id = ["no"], text = with.no, gold = true}, {id = ["yes"], text = with.yes, color = Parts.BAD}], []]

	func press(id: Array) -> void:
		if id == ["no"]:
			host.close()
		elif id == ["yes"]:
			with.then.call()


class Pause extends Plain:
	func pausable() -> bool:
		return false

	func escape() -> void:
		host.close()

	func heading() -> Array:
		return ["PAUSED", host.about_run()]

	func columns() -> Array:
		return [[{id = ["keep"], text = "KEEP PLAYING", gold = true}, {id = ["menu"], text = "RETURN TO MENU"}, _words("YOUR RUN IS SAVED."), {space = 14}, {id = ["quit"], text = "QUIT RUN", color = Parts.BAD}], _settings()]

	func press(id: Array) -> void:
		match id[0] if id else "":
			"keep": host.close()
			"menu": host.to_menu()
			"quit": host.open("ask", {title = "QUIT THIS RUN?", text = "IT WILL BE GONE FOR GOOD.", yes = "QUIT RUN", no = "KEEP PLAYING",
				then = func(): host.open("ask", {title = "ARE YOU SURE?", text = "THIS CAN'T BE UNDONE.", yes = "YES, QUIT RUN", no = "KEEP PLAYING", then = host.quit_run})})
			"log": host.switch_log()


## Your deck by play, and your schemes. With an offer ({section, slot, offer}), it is where a card is picked for it.
class Playbook extends Plain:
	func _view() -> Dictionary:
		return host.run.shop.playbook(null, with.offer.kind) if with else host.run.playbook_view()

	func heading() -> Array:
		return [with.offer.kind, with.offer.line] if with else ["PLAYBOOK", "%d CARDS" % _view().count]

	func columns() -> Array:
		var view := _view()
		var made := []
		for play in view.plays:
			var column := [_words(play.name, Parts.GOLD, 26)]
			for one in play.cards:
				var name: String = one.effect if one.effect else "PLAIN"
				var more: String = " + WINDOW" if one.upgraded else ""
				if with:
					column.append({id = ["card", one.ids[0]], text = name + more, small = "X%d" % one.count, off = one.why != "", on = chosen == one.ids[0]})
					continue
				column.append(_words("%dX %s%s%s" % [one.count, name, more, "  (%d LEFT)" % one.left if one.left >= 0 else ""]))
				if one.effect:
					column.append(_words(one.line, Parts.QUIET, 20))
			if not with:
				var scheme: Dictionary = view.schemes[play.family]
				column += [{space = 10}, _words(scheme.name, Parts.LINE, 24), _words("%dX %s" % [scheme.count, scheme.line] if scheme.count else "NO UPGRADES", Parts.QUIET, 20)]
			made.append(column)
		return made

	func foot() -> Dictionary:
		return {id = ["use"], text = with.offer.kind if chosen != null else "PICK A CARD", gold = true, off = chosen == null, small = "%d AP" % with.offer.price} if with else {id = ["close"], text = "BACK", gold = true}

	func look() -> void:
		super()
		if with:
			placed.append({id = ["close"], text = "CANCEL", rect = Rect2(p.safe.position.x, placed[0].rect.position.y, 260, 72)})

	func press(id: Array) -> void:
		match id[0] if id else "":
			"card":
				chosen = id[1]
				refresh()
			"close": host.close()
			"use":
				if not decide("buy", [with.section, with.slot, chosen]):
					host.close()


class Depth extends Plain:
	func heading() -> Array:
		return ["DEPTH CHART", "EVERYONE YOU HAVE"]

	func columns() -> Array:
		var view: Dictionary = host.run.team_view()
		var made := []
		for half in 2:
			var column := [_words(["OFFENSE", "DEFENSE"][half], Parts.GOLD, 24)]
			for who in view.players.slice(half * 4, half * 4 + 4):
				column.append(_words("%s %s" % [who.perk, who.position], Color.WHITE, 22))
				column.append(_words("  ".join(who.stats.map(func(one): return "%s %s" % [one[0], one[1]])), Parts.BARS, 20))
				column.append(_words(_tag(who), Parts.QUIET, 20))
				if who.upgrades:
					column.append(_words(", ".join(who.upgrades.map(func(one): return "%s%s" % [one.line, " X%d" % one.count if one.count > 1 else ""])), Parts.GOLD, 20))
			made.append(column)
		var staff := [_words("COACHES", Parts.GOLD, 24)]
		for one in view.heads + view.coaches:
			staff += [_words(one.name, Color.WHITE, 22), _words(_tag(one), Parts.QUIET, 20)]
		return made + [staff]

	func foot() -> Dictionary:
		return {id = ["close"], text = "BACK", gold = true}

	func press(id: Array) -> void:
		if id == ["close"]:
			host.close()


class Bracket extends Plain:
	func heading() -> Array:
		var season: Dictionary = host.run.season_view()
		return ["PLAYOFFS", "%s: LOSE AND YOU ARE OUT" % season.round_name]

	func columns() -> Array:
		var rounds: Array = host.run.season_view().bracket
		return range(3).map(func(i):
			var column := [_words(host.run.ROUNDS[i], Parts.GOLD, 26)]
			for game in rounds[i] if i < rounds.size() else []:
				for one in game:
					column.append(_words("%d  %s%s" % [one.seed, one.name, "  WON" if one.won else ""], Parts.GOLD if one.you else Color.WHITE, 24))
				column.append({space = 16})
			return column)

	func foot() -> Dictionary:
		return {id = ["next"], text = "GO TO THE SHOP", gold = true}

	func press(id: Array) -> void:
		if id == ["next"]:
			decide("seen")


class Ending extends Plain:
	func pausable() -> bool:
		return false

	func heading() -> Array:
		return [{CHAMPION = "CHAMPIONS!", FIRED = "FIRED", ELIMINATED = "ELIMINATED"}[host.run.ending], host.run.name]

	func columns() -> Array:
		var season: Dictionary = host.run.season_view()
		var words: String = {CHAMPION = "YOU WON THE CHAMPIONSHIP!", FIRED = "%d LOSSES. YOUR RUN ENDED IN WEEK %d." % [season.record[1], season.week], ELIMINATED = "YOU LOST IN THE %s." % season.round_name}[season.ending]
		return [[_words(words, Parts.GOLD, 26), _words("%d WINS AND %d LOSSES IN THE SEASON, ON %s." % (season.record + [season.difficulty]), Color.WHITE, 24), {space = 20}, {id = ["new"], text = "NEW RUN", gold = true}, {id = ["menu"], text = "RETURN TO MENU"}],
			[_words("YOUR PLAYERS", Parts.GOLD, 26)] + host.run.team_view().players.map(func(who): return _words("%s %s" % [who.perk, who.position], Color.WHITE, 24))]

	func press(id: Array) -> void:
		if id == ["new"]:
			host.new_run(host.run.difficulty)
		elif id == ["menu"]:
			host.to_menu()

	func escape() -> void:
		host.to_menu()
