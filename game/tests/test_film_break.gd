extends TestCase
## FilmBreak: a break file and its fixtures loaded into a set of filmed shots, every way a break
## fails to load, the nine pro shots as a set, and the balls' values.

const HarnessScript := preload("res://scripts/autoload/harness.gd")
const SAMPLE := "res://tests/data/film_break_sample.json"
const TEMP_DIR := "user://test_film_break"
const TEMP_POSITIONS := "user://test_film_break/positions"
const BROWN := "film_osullivan_baulk_cushion"

var _log_start := 0


func test_a_good_break_loads_with_its_fixtures() -> void:
	_mark_log()
	var film := FilmBreak.load_break(SAMPLE)
	check(not film.has("error"), "loads: %s" % film.get("error"))
	check_eq(_logged("film.error"), [], "no error logged")
	check_eq([film.get("set"), film.get("title"), film.get("player"), film.get("opponent"), film.get("event")],
			["film_break_sample", "Sample break", "A. Player", "B. Opponent", "Test event"], "the break's own words")
	check(film.get("year") is int and film.get("year") == 2026, "year as an integer: %s" % film.get("year"))
	var shots: Array = film.get("shots", [])
	check_eq(shots.size(), 3, "three shots")
	var listed: Array = (JSON.parse_string(FileAccess.get_file_as_string(SAMPLE)) as Dictionary)["shots"]
	for i in mini(shots.size(), listed.size()):
		var shot: Dictionary = shots[i]
		var name: String = listed[i]["position"]
		var fixture: Dictionary = _fixture(Practice.POSITIONS_DIR, name)
		var measured: Dictionary = fixture["measured"]
		var position: Dictionary = HarnessScript.position_from_fixture(fixture)
		check_eq(shot["n"], i + 1, "%s numbered from 1" % name)
		check_eq([shot["position"], shot["ball"], shot["hint"]], [name, listed[i]["ball"], listed[i]["hint"]],
				"%s: its entry" % name)
		check(Practice.same_balls(shot["balls"], position["balls"]), "%s: the fixture's balls" % name)
		check_eq(shot["cue_ball"], int(position["cue_ball"]), "%s: cue ball" % name)
		for key: String in Practice.STRIKE_KEYS:
			check_eq(shot["strike"][key], float(fixture["strike"][key]), "%s: strike %s" % [name, key])
		check_eq(shot["object_ball"], int(measured["object_ball"]), "%s: object ball" % name)
		check_eq(shot["balls"][shot["object_ball"]]["ball"], shot["ball"], "%s: the object ball is the named one" % name)
		check_eq(shot["pocket"], str(measured.get("pocket", "")), "%s: pocket" % name)
		if measured.has("stop"):
			var r: Array = measured["stop"]["r"]
			check_eq(shot.get("stop"), Vector2(float(r[0]), float(r[1])), "%s: the film's stop" % name)
		else:
			check(not shot.has("stop"), "%s: no stop when the film has none" % name)


func test_stop_and_pocket_come_from_the_fixture() -> void:
	var fixture := _fixture(Practice.POSITIONS_DIR, BROWN)
	fixture["measured"]["stop"] = {"r": [0.512, -0.25], "t_s": 3.1}
	fixture["measured"]["pocket"] = "baulk_left"
	_write_json(TEMP_POSITIONS.path_join("with_stop.json"), fixture)
	var no_stop := _fixture(Practice.POSITIONS_DIR, BROWN)
	no_stop["measured"].erase("stop")
	no_stop["measured"].erase("pocket")
	_write_json(TEMP_POSITIONS.path_join("no_stop.json"), no_stop)
	_write_break("stops", [_entry("with_stop", "brown"), _entry("no_stop", "brown")])
	var film := FilmBreak.load_break(TEMP_DIR.path_join("stops.json"), TEMP_POSITIONS)
	check(not film.has("error"), "loads: %s" % film.get("error"))
	var shots: Array = film.get("shots", [{}, {}])
	check_eq(shots[0].get("stop"), Vector2(0.512, -0.25), "the stop as a Vector2")
	check_eq(shots[0].get("pocket"), "baulk_left", "the pocket")
	check(not shots[1].has("stop"), "no stop")
	check_eq(shots[1].get("pocket"), "", "no pocket")
	_clean()


func test_every_way_a_break_fails_names_the_file_and_the_shot() -> void:
	var good := _fixture(Practice.POSITIONS_DIR, BROWN)
	_write_json(TEMP_POSITIONS.path_join("good.json"), good)
	var no_strike := good.duplicate(true)
	no_strike.erase("strike")
	_write_json(TEMP_POSITIONS.path_join("no_strike.json"), no_strike)
	var bad_stop := good.duplicate(true)
	bad_stop["measured"]["stop"] = {"r": [0.1]}
	_write_json(TEMP_POSITIONS.path_join("bad_stop.json"), bad_stop)
	var no_object := good.duplicate(true)
	no_object["measured"].erase("object_ball")
	_write_json(TEMP_POSITIONS.path_join("no_object.json"), no_object)
	var cases := {
		"no_shots": [[], "has no shots", 0, ""],
		"missing_fixture": [[_entry("good", "brown"), _entry("no_such_position", "red")], "no_such_position", 2,
				"no_such_position"],
		"no_strike": [[_entry("no_strike", "brown")], "no strike", 1, "no_strike"],
		"cue_ball": [[_entry("good", "brown"), _entry("good", "brown"), _entry("good", "cue")], "not a snooker ball",
				3, "good"],
		"no_ball": [[{"position": "good", "hint": "x"}], "not a snooker ball", 1, "good"],
		"wrong_ball": [[_entry("good", "red")], "object ball is the brown", 1, "good"],
		"bad_stop": [[_entry("bad_stop", "brown")], "measured.stop.r", 1, "bad_stop"],
		"no_object": [[_entry("no_object", "brown")], "object_ball", 1, "no_object"],
		"no_hint": [[{"position": "good", "ball": "brown"}], "no hint", 1, "good"],
	}
	for set_name: String in cases:
		var c: Array = cases[set_name]
		_write_break(set_name, c[0])
		var path := TEMP_DIR.path_join(set_name + ".json")
		_mark_log()
		var film := FilmBreak.load_break(path, TEMP_POSITIONS)
		var why := str(film.get("error", ""))
		check(film.has("error") and not film.has("shots"), "%s fails: %s" % [set_name, film])
		check(why.contains(path) and why.contains(c[1]), "%s: the reason names the file and what: %s" % [set_name, why])
		if int(c[2]) > 0:
			check(why.contains("shot %d (%s)" % [c[2], c[3]]), "%s: and the shot: %s" % [set_name, why])
		var logged := _logged("film.error")
		check_eq(logged.size(), 1, "%s: logged once" % set_name)
		if logged.size() == 1:
			check_eq(logged[0].get("set"), set_name, "%s: the set" % set_name)
			check_eq(logged[0].get("why"), why, "%s: the reason" % set_name)
			check_eq(logged[0].get("n"), float(c[2]) if int(c[2]) > 0 else null, "%s: the shot's number" % set_name)
			check_eq(logged[0].get("position"), c[3] if not String(c[3]).is_empty() else null, "%s: its position" % set_name)
	_mark_log()
	var missing := FilmBreak.load_break(TEMP_DIR.path_join("no_such_break.json"), TEMP_POSITIONS)
	check(str(missing.get("error", "")).contains("no_such_break.json"), "no file: %s" % missing)
	check_eq(_logged("film.error").size(), 1, "logged")
	for key: String in ["title", "player", "event", "year"]:
		var file := {"title": "T", "player": "P", "event": "E", "year": 1997, "shots": [_entry("good", "brown")]}
		file.erase(key)
		_write_json(TEMP_DIR.path_join("no_%s.json" % key), file)
		var film := FilmBreak.load_break(TEMP_DIR.path_join("no_%s.json" % key), TEMP_POSITIONS)
		check(str(film.get("error", "")).contains("no " + key), "no %s: %s" % [key, film])
	_clean()


func test_the_pro_shots_as_a_set() -> void:
	var practice := Practice.load_all()
	_mark_log()
	var film := FilmBreak.from_practice(practice)
	check_eq(_logged("film.error"), [], "nothing left out")
	check_eq([film.get("set"), film.get("player"), film.get("year")], [FilmBreak.PRO_SHOTS, "", 0], "the set")
	var shots: Array = film.get("shots", [])
	check_eq(shots.size(), practice.size(), "every practice shot")
	for i in mini(shots.size(), practice.size()):
		var shot: Dictionary = shots[i]
		var name: String = practice[i]["position"]
		var measured: Dictionary = _fixture(Practice.POSITIONS_DIR, name)["measured"]
		check_eq([shot["n"], shot["position"], shot["title"], shot["hint"]],
				[i + 1, name, practice[i]["title"], practice[i]["hint"]], "%s: in order with its words" % name)
		check_eq(shot["object_ball"], int(measured["object_ball"]), "%s: object ball" % name)
		check_eq(shot["ball"], practice[i]["balls"][int(measured["object_ball"])]["ball"], "%s: ball" % name)
		check(FilmBreak.points(shot["ball"]) > 0, "%s pots a snooker ball" % name)
		check(Practice.same_balls(shot["balls"], practice[i]["balls"]) and shot["strike"] == practice[i]["strike"]
				and shot["cue_ball"] == practice[i]["cue_ball"], "%s: the position and strike as Practice loads them" % name)
		check_eq(shot.has("stop"), measured.has("stop"), "%s: a stop when the film has one" % name)


func test_a_pro_shot_without_its_object_ball_is_left_out() -> void:
	var practice := Practice.load_all()
	var no_object := _fixture(Practice.POSITIONS_DIR, BROWN)
	no_object["measured"].erase("object_ball")
	_write_json(TEMP_POSITIONS.path_join(BROWN + ".json"), no_object)
	_write_json(TEMP_POSITIONS.path_join("selby_blue.json"), _fixture(Practice.POSITIONS_DIR, "selby_blue"))
	var two: Array[Dictionary] = []
	for shot in practice:
		if shot["position"] in [BROWN, "selby_blue"]:
			two.append(shot)
	_mark_log()
	var film := FilmBreak.from_practice(two, TEMP_POSITIONS)
	var shots: Array = film.get("shots", [])
	check(shots.size() == 1 and shots[0]["position"] == "selby_blue" and shots[0]["n"] == 1, "the other stays: %s" % [
			shots.map(func(s: Dictionary) -> String: return s["position"])])
	var logged := _logged("film.error")
	check(logged.size() == 1 and logged[0].get("position") == BROWN and logged[0].get("set") == FilmBreak.PRO_SHOTS,
			"the one left out is logged: %s" % [logged])
	_mark_log()
	var none: Array[Dictionary] = []
	check(FilmBreak.from_practice(none).has("error"), "no shots, no set")
	check_eq(_logged("film.error").size(), 1, "logged")
	_clean()


func test_points() -> void:
	var values := {"red": 1, "yellow": 2, "green": 3, "brown": 4, "blue": 5, "pink": 6, "black": 7}
	for ball: String in values:
		check_eq(FilmBreak.points(ball), values[ball], ball)
	for ball: String in ["cue", "", "Red", "purple"]:
		check_eq(FilmBreak.points(ball), 0, "%s is no ball" % JSON.stringify(ball))


func _entry(position_name: String, ball: String) -> Dictionary:
	return {"position": position_name, "ball": ball, "hint": "A hint."}


func _write_break(set_name: String, shots: Array) -> void:
	_write_json(TEMP_DIR.path_join(set_name + ".json"), {"title": "Temp", "player": "P", "opponent": "O",
			"event": "E", "year": 1997, "shots": shots})


func _fixture(dir: String, position_name: String) -> Dictionary:
	return JSON.parse_string(FileAccess.get_file_as_string(dir.path_join(position_name + ".json")))


func _write_json(path: String, value: Variant) -> void:
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(JSON.stringify(value))
	file.close()


func _clean() -> void:
	for dir: String in [TEMP_POSITIONS, TEMP_DIR]:
		for file in DirAccess.get_files_at(dir):
			DirAccess.remove_absolute(dir.path_join(file))
		DirAccess.remove_absolute(dir)


func _mark_log() -> void:
	OfsLog.flush()
	_log_start = FileAccess.get_file_as_bytes(OfsLog.file_path()).size()


## The data of each `event` logged since _mark_log, read from the session file.
func _logged(event: String) -> Array[Dictionary]:
	OfsLog.flush()
	var text := FileAccess.get_file_as_bytes(OfsLog.file_path()).slice(_log_start).get_string_from_utf8()
	var found: Array[Dictionary] = []
	for line in text.split("\n", false):
		var parsed: Variant = JSON.parse_string(line)
		if parsed is Dictionary and (parsed as Dictionary).get("event") == event:
			found.append((parsed as Dictionary).get("data", {}))
	return found
