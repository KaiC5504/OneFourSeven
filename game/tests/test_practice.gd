extends TestCase
## The pro shots' data (practice design 6.4): the list loads, every filmed strike pots its ball and
## the aim the player is given turns into the filmed one. The screen they are played on is
## test_practice_main.gd's.

const TEMP_INDEX := "user://test_practice_index.json"
const TEMP_POSITIONS := "user://test_practice_positions"
const TRUMP := "film_trump_screw_left"

var _log_start := 0


func test_every_listed_shot_loads() -> void:
	var index: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(Practice.INDEX_PATH))
	var listed: Array = index["shots"]
	check(listed.size() >= 9, "the nine filmed shots are listed: %d" % listed.size())
	_mark_log()
	var shots := Practice.load_all()
	check_eq(shots.size(), listed.size(), "every listed shot loads")
	check_eq(_logged("app.error"), [], "nothing left out")
	var seen := {}
	for i in shots.size():
		var shot := shots[i]
		check_eq(shot["position"], listed[i]["position"], "menu order kept")
		check(not seen.has(shot["position"]), "%s listed once" % shot["position"])
		seen[shot["position"]] = true
		check(not String(shot["title"]).is_empty() and not String(shot["hint"]).is_empty(), "%s has its words" % shot["position"])
		check_eq(FreeTable.ball_list_problems(shot["balls"], shot["cue_ball"]), [], "%s is a table" % shot["position"])
		check_eq(FreeTable.off_table_problems(shot["balls"]), [], "%s on the cloth" % shot["position"])
		check_eq((shot["strike"] as Dictionary).keys(), Practice.STRIKE_KEYS, "%s strike" % shot["position"])


func test_a_bad_entry_is_left_out_and_logged() -> void:
	DirAccess.make_dir_recursive_absolute(TEMP_POSITIONS)
	var good: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(Practice.POSITIONS_DIR.path_join(TRUMP + ".json")))
	var no_strike := good.duplicate(true)
	no_strike.erase("strike")
	var files := {"good": good, "no_strike": no_strike, "no_balls": {"cue_ball": 0}}
	for file_name: String in files:
		_write(TEMP_POSITIONS.path_join(file_name + ".json"), JSON.stringify(files[file_name]))
	var entries := [
		{"position": "good", "title": "Good", "hint": "Plays"},
		{"position": "no_such_position", "title": "Missing", "hint": "x"},
		{"position": "../good", "title": "Not a name", "hint": "x"},
		{"position": "good", "hint": "no title"},
		{"position": "no_strike", "title": "No strike", "hint": "x"},
		{"position": "no_balls", "title": "No balls", "hint": "x"},
		"not an object",
	]
	_write(TEMP_INDEX, JSON.stringify({"shots": entries}))
	_mark_log()
	var shots := Practice.load_all(TEMP_INDEX, TEMP_POSITIONS)
	check_eq(shots.size(), 1, "only the good one")
	if shots.size() == 1:
		check_eq(shots[0]["title"], "Good", "the good one")
	check_eq(_logged("app.error").size(), entries.size() - 1, "each bad entry logged")
	_mark_log()
	check_eq(Practice.load_all("user://no_such_index.json"), [], "no index, no shots")
	check_eq(_logged("app.error").size(), 1, "and that is logged")
	for file_name: String in files:
		DirAccess.remove_absolute(TEMP_POSITIONS.path_join(file_name + ".json"))
	DirAccess.remove_absolute(TEMP_POSITIONS)
	DirAccess.remove_absolute(TEMP_INDEX)


func test_every_filmed_strike_pots_its_ball() -> void:
	for shot in Practice.load_all():
		var fixture: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(
				Practice.POSITIONS_DIR.path_join(String(shot["position"]) + ".json")))
		var object := int(fixture["measured"]["object_ball"])
		var record := Physics.simulate(shot["balls"], shot["cue_ball"], shot["strike"],
				{"shot_id": "test-practice", "mode": "test", "strike_mode": "demo"})
		check(record != null, "%s plays" % shot["position"])
		if record == null:
			continue
		var final_balls := record.final_balls()
		check(int((final_balls[object] as Dictionary).get("pocket", -1)) >= 0, "%s pots its %s" % [shot["position"],
				shot["balls"][object]["ball"]])
		check_eq(int((final_balls[int(shot["cue_ball"])] as Dictionary).get("pocket", -1)), -1,
				"%s keeps the cue ball up" % shot["position"])


func test_the_players_aim_turns_into_the_filmed_one() -> void:
	for shot in Practice.load_all():
		var balls: Array[Dictionary] = shot["balls"]
		var strike: Dictionary = shot["strike"]
		var forced := Physics.min_cue_elevation(balls, shot["cue_ball"], strike)
		var aim := Practice.player_aim(Physics.predict, balls, shot["cue_ball"], strike, forced)
		var set_up := strike.duplicate()
		set_up["aim_rad"] = aim
		var solved := SpinAim.solve(Physics.predict, balls, shot["cue_ball"], set_up, forced)
		check_near(angle_difference(float(strike["aim_rad"]), float(solved["aim_rad"])), 0.0, 2.0e-5,
				"%s: the allowance gives back the filmed aim" % shot["position"])
		if absf(float(strike["tip_x"])) > 0.1:
			check(absf(angle_difference(aim, float(strike["aim_rad"]))) > 1.0e-4, "%s: side turns the aim" % shot["position"])


func test_same_balls() -> void:
	var a: Array[Dictionary] = [{"ball": "cue", "index": 0, "x": 0.1, "y": 0.2}, {"ball": "red", "index": 3, "x": 1.0, "y": 0.0}]
	var b: Array[Dictionary] = [{"ball": "cue", "index": 0, "x": 0.1, "y": 0.2}, {"ball": "red", "index": 3, "x": 1.0, "y": 0.0}]
	check(Practice.same_balls(a, b), "the same")
	b[1]["x"] = 1.0 + 1e-12
	check(not Practice.same_balls(a, b), "a ball moved")
	b.remove_at(1)
	check(not Practice.same_balls(a, b), "a ball gone")


func _write(path: String, text: String) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(text)
	file.close()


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
