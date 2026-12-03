extends TestCase
## The Practice menu and the filmed shots on the real scene (practice design 5 and 6): Home's
## Practice, the menu's rows and where each leads back to, the pro shots stepped through and
## played (Your shot, Again, Show me, Next), a break watched to its summary, paused, stepped and
## taken over, Watch a 147 with its strip and dots, and the harness's commands for all of it.

const MainScript := preload("res://scripts/main.gd")
const HarnessScript := preload("res://scripts/autoload/harness.gd")
const HudScript := preload("res://scripts/hud.gd")
const SAMPLE := "res://tests/data/film_break_sample.json"
const TEMP_DIR := "user://test_practice_main"
const TRUMP := "film_trump_screw_left"
const TRUMP_AT := 1
const STROKE_CONTROLS: Array[String] = ["SpinWidget", "ElevationControl", "FineTuneWheel", "StrokeCue", "PullCue"]

var _log_start := 0


func test_practice_opens_from_home_and_back_returns_there() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var home: HomeScreen = hud.get_node("HomeScreen")
	var menu: PracticeMenu = hud.get_node("PracticeMenu")
	check(home.visible and not menu.visible, "the app opens at Home")
	for id: String in ["play", "practice", "free_table", "settings"]:
		check(home.button(id) != null and home.button(id).is_visible_in_tree(), "Home has %s" % id)
	check(home.button("watch") == null, "and no Watch a 147")
	home.button("practice").pressed.emit()
	check(menu.visible and not home.visible, "Practice opens its menu in Home's place")
	check_eq([main.harness_state()["mode"], main.harness_state()["screen"]], ["home", "practice"], "mode and screen")
	check((main.get_node("CameraRig") as CameraRig).is_held(), "over the whole table")
	check_eq(menu.texts().keys(), ["pro_shots", "break", "watch_147", "solo"], "its four rows")
	menu.control("back").pressed.emit()
	check(home.visible and not menu.visible, "Back returns Home")
	check_eq(main.harness_state()["screen"], "home", "the screen")
	check_eq(_screens(), [["home", "practice"], ["practice", "home"]], "each change of screen is logged")
	check_eq(_logged("practice.opened"), [], "no row was chosen")
	main.free()


func test_rows_that_cant_be_chosen_say_why_and_do_nothing() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var home: HomeScreen = hud.get_node("HomeScreen")
	var menu: PracticeMenu = hud.get_node("PracticeMenu")
	DirAccess.make_dir_recursive_absolute(TEMP_DIR)
	var empty: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(SAMPLE))
	empty["shots"] = []
	_write(TEMP_DIR.path_join("empty.json"), JSON.stringify(empty))
	main.break_path = TEMP_DIR.path_join("empty.json")
	home.button("practice").pressed.emit()
	var said := menu.texts()
	check(not said["break"]["enabled"] and said["break"]["line"] == MainScript.BREAK_NOTE,
			"a break with no shots is off and says so: %s" % [said["break"]])
	check_eq(said["solo"]["enabled"], MainScript.SOLO_BUILT, "the solo frame follows SOLO_BUILT")
	if not MainScript.SOLO_BUILT:
		check_eq(said["solo"]["line"], MainScript.SOLO_NOTE, "and says it is to come")
	check(said["pro_shots"]["enabled"] and said["watch_147"]["enabled"], "the other two can be chosen")
	_mark_log()
	menu.control("break").pressed.emit()
	if not MainScript.SOLO_BUILT:
		menu.control("solo").pressed.emit()
	check(menu.visible and main.harness_state()["screen"] == "practice", "a row that is off does nothing")
	check_eq(_logged("practice.opened"), [], "and logs nothing")
	check_eq(_logged("app.error"), [], "nor an error")

	main.break_path = SAMPLE
	menu.control("back").pressed.emit()
	home.button("practice").pressed.emit()
	said = menu.texts()
	check(said["break"]["enabled"] and said["break"]["line"] == PracticeMenu.LINES["break"],
			"a break with shots comes alive by itself: %s" % [said["break"]])

	main.break_path = TEMP_DIR.path_join("no_such_break.json")
	_mark_log()
	menu.control("back").pressed.emit()
	home.button("practice").pressed.emit()
	menu.control("back").pressed.emit()
	home.button("practice").pressed.emit()
	check(not menu.texts()["break"]["enabled"], "a missing break is off")
	check_eq(_logged("app.error").size(), 1, "and that is logged, once")
	DirAccess.remove_absolute(TEMP_DIR.path_join("empty.json"))
	DirAccess.remove_absolute(TEMP_DIR)
	main.free()


func test_pro_shots_lists_the_nine_and_steps_through_them() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var home: HomeScreen = hud.get_node("HomeScreen")
	var menu: PracticeMenu = hud.get_node("PracticeMenu")
	var list: ProShotsList = hud.get_node("ProShotsList")
	var strip: ShotStrip = hud.get_node("ShotStrip")
	var pro := FilmBreak.from_practice(Practice.load_all())
	var shots: Array = pro["shots"]
	check_eq(shots.size(), 9, "the nine filmed shots")
	home.button("practice").pressed.emit()
	_mark_log()
	menu.control("pro_shots").pressed.emit()
	check_eq(_logged("practice.opened"), [{"row": "pro_shots"}], "the row is logged")
	check(list.visible and not menu.visible, "the list in the menu's place")
	check_eq(main.harness_state()["screen"], "pro_shots", "its screen")
	var titles: Array = []
	for shot: Dictionary in shots:
		titles.append(shot["title"])
	check_eq(Array(list.titles()), titles, "the nine titles")
	list.control("back").pressed.emit()
	check(menu.visible and not list.visible and main.harness_state()["screen"] == "practice", "Back returns to the menu")

	menu.control("pro_shots").pressed.emit()
	list.control("shot_0").pressed.emit()
	check(not list.visible and strip.visible, "a shot opens the filmed shots' screen")
	check_eq([main.harness_state()["mode"], main.harness_state()["screen"]], ["film", "film"], "mode and screen")
	var state := main.harness_film_state()
	check_eq([state["set"], state["mode"], state["phase"], state["n"], state["of"]], ["pro_shots", "yours", "ready", 1, 9],
			"the first shot, the player's, with nothing watched first")
	check_eq([Array(state["controls"]), Array(state["dimmed"])], [["back", "forward", "show_me", "close"], ["back"]],
			"the first has Back dimmed, and no shot has Watch")
	check(strip.button("back").disabled and strip.button("back").visible, "on the strip too: in place, dimmed")
	var controls_row := strip.get_node("Row/Controls") as Control
	await tree.process_frame
	await tree.process_frame
	var row_at := controls_row.global_position.x
	check_eq([state["break_points"], state["strip"]["break"]], [-1, ""], "no break is counted")
	for i in range(0, shots.size()):
		if i > 0:
			strip.button("forward").pressed.emit()
			await tree.process_frame
			await tree.process_frame
		state = main.harness_film_state()
		var shot: Dictionary = shots[i]
		check_eq([state["n"], state["position"], state["mode"], state["phase"]], [i + 1, shot["position"], "yours", "ready"],
				"forward to shot %d" % (i + 1))
		check_eq(state["strip"]["title"], ShotStrip.title_for(i + 1, 9, shot["ball"]), "%s: the strip names it" % shot["position"])
		check_eq(state["strip"]["line"], shot["hint"], "%s: with its hint" % shot["position"])
		check_eq(state["ring"] != null, shot.has("stop"), "%s: a ring where the film's white stopped, when it was measured"
				% shot["position"])
		check(_same(main.harness_state()["balls"], shot["balls"]), "%s is on the table" % shot["position"])
		check_eq(controls_row.global_position.x, row_at, "%s: the buttons stay where they were" % shot["position"])
	check_eq([Array(state["controls"]), Array(state["dimmed"])], [["back", "forward", "show_me", "close"], ["forward"]],
			"the last has Forward dimmed")
	check(strip.button("forward").disabled and not strip.button("back").disabled, "on the strip too")
	var refused := main.harness_film_press("forward")
	check(str(refused.get("error", "")).contains("dimmed"), "the harness cannot press it: %s" % [refused.get("error")])
	strip.button("back").pressed.emit()
	check_eq(main.harness_film_state()["n"], 8, "Back steps back")
	_mark_log()
	strip.button("close").pressed.emit()
	check(list.visible and not strip.visible, "the strip's Back returns to the list")
	check_eq([main.harness_state()["mode"], main.harness_state()["screen"]], ["home", "pro_shots"], "mode and screen")
	check_eq(main.harness_film_state()["open"], false, "the filmed shots are closed")
	var closed := _logged("film.closed")
	check(closed.size() == 1 and closed[0]["why"] == "back", "logged once: %s" % [closed])
	check_eq(_logged("app.error"), [], "with no error")
	main.free()


func test_your_shot_again_show_me_and_next_on_a_pro_shot() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var table: FreeTable = main.get_node("FreeTable")
	var rig: CameraRig = main.get_node("CameraRig")
	var aim: AimControl = main.get_node("AimControl")
	var strip: ShotStrip = hud.get_node("ShotStrip")
	var list: ProShotsList = hud.get_node("ProShotsList")
	var setup: ShotSetup = main.setup
	var free_before: Array = table.balls.duplicate(true)
	setup.set_tip(0.2, 0.1)
	var shot: Dictionary = FilmBreak.from_practice(Practice.load_all())["shots"][TRUMP_AT]
	var strike: Dictionary = shot["strike"]
	check_eq(shot["position"], TRUMP, "Trump's black is the second pro shot")
	_open_pro_shot(main, TRUMP_AT)
	await tree.process_frame

	var state := main.harness_film_state()
	check_eq([state["mode"], state["phase"], state["n"]], ["yours", "ready", TRUMP_AT + 1], "his shot")
	check_eq(state["strip"]["title"], "2 of 9 · Black", "the strip names it")
	check_eq([state["strip"]["line"], state["strip"]["tip_dot"], state["strip"]["pace"]], [shot["hint"], false, -1.0],
			"with the hint, the tip and the pace hidden")
	check_eq([state["dots"], state["potted_dots"]], [0, 0], "no dots")
	var stop: Vector2 = shot["stop"]
	check(state["ring"] != null and Vector2(state["ring"][0], state["ring"][1]).distance_to(stop) < 1e-4,
			"a ring where the film's white stopped: %s" % [state["ring"]])
	check(state["controls_shown"] and state["cued"] and not state["view"], "his controls and his cue, no view button")
	var cue_left := (hud.get_node("PullCue") as Control).position.x
	check_eq(strip.covered_rect().end.x, cue_left - HudScript.GAP,
			"the strip takes the view button's room up to the power cue")
	_check_shown(main, ["SpinWidget", "ElevationControl", "StrokeCue"], "his shot")
	check(aim.enabled and (hud.get_node("SpinWidget") as Control).mouse_filter == Control.MOUSE_FILTER_STOP, "live")
	check((main.get_node("Guides/AimLine") as Node3D).visible, "with his guides")
	check_eq([setup.tip_x, setup.tip_y], [0.0, 0.0], "spin and power are his own, from centre ball")
	check(absf(angle_difference(setup.aim_rad, float(strike["aim_rad"]))) < 0.05, "the aim is on the pot's line")
	check(_same(main.harness_state()["balls"], shot["balls"]), "the position is on the table")
	check(_same(table.balls, free_before), "the free table is left as it was")
	check(not rig.is_held() and not rig.is_easing(), "the camera cuts behind the white")

	# The filmed strike, played by him: a pot, measured against the film's white.
	_mark_log()
	var played := main.harness_film_shot(strike)
	check(played.has("shot_id") and main.is_playing(), "his shot plays: %s" % played)
	var inputs := _logged("shot.input")
	check(inputs.size() == 1 and inputs[0]["mode"] == "film" and inputs[0]["strike_mode"] == "harness",
			"logged as his, on the filmed shots' table: %s" % [inputs])
	var cameras := _logged("shot.camera")
	check(cameras.size() == 1 and cameras[0].get("reason", "") != "practice", "with the shot cycle's own cameras: %s" % [cameras])
	check(not (hud.get_node("SpinWidget") as Control).mouse_filter == Control.MOUSE_FILTER_STOP, "the controls wait while it plays")
	main.skip_shot()
	await _until_stopped(main)
	state = main.harness_film_state()
	check_eq([state["mode"], state["phase"]], ["yours", "after"], "judged")
	var line := String(state["result"])
	check(line == "Potted · on his white" or line.begins_with("Potted · ") and line.ends_with(" cm from his white"),
			"the result line for a pot: %s" % line)
	check_eq(state["strip"]["line"], line, "on the strip")
	check_eq(Array(state["controls"]), ["again", "show_me", "next", "close"], "Again, Show me, Next")
	var attempts := _logged("film.attempt")
	check(attempts.size() == 1 and attempts[0]["potted"] == true and attempts[0]["in_off"] == false
			and attempts[0].has("stop_m") and attempts[0]["shot_id"] == played.get("shot_id"), "the attempt is logged: %s" % [attempts])
	check(state["ring"] != null and state["dots"] == 0, "the ring stays, still no dots")
	var results := _logged("shot.result")
	check(results.size() == 1 and results[0].has("next_ball"), "shot.result: %s" % [results])
	check_eq((main.harness_state()["balls"] as Array).size(), (shot["balls"] as Array).size() - 1, "the black has gone")
	check(rig.is_easing(), "the camera swoops back behind the white")

	# Playing on from where the balls lie is no attempt at the filmed shot.
	_mark_log()
	check(main.harness_film_shot({"aim_rad": 0.3, "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0, "speed_m_s": 1.0}).has("shot_id"),
			"he may play on")
	main.skip_shot()
	await _until_stopped(main)
	check_eq(_logged("film.attempt"), [], "which is not judged")
	check_eq(_logged("app.error"), [], "nor an error")
	check_eq(main.harness_film_state()["result"], line, "the result stands")

	strip.button("again").pressed.emit()
	state = main.harness_film_state()
	check_eq([state["mode"], state["phase"], state["strip"]["line"]], ["yours", "ready", shot["hint"]], "Again: the shot afresh")
	check(_same(main.harness_state()["balls"], shot["balls"]), "the position is back")
	check(not rig.is_held() and not rig.is_easing(), "with a cut")

	var miss := _strike_that(shot, false)
	check(not miss.is_empty(), "a strike that misses")
	_mark_log()
	main.harness_film_shot(miss)
	main.skip_shot()
	await _until_stopped(main)
	state = main.harness_film_state()
	check_eq([state["result"], state["strip"]["line"]], ["Missed", "Missed"], "the result line for a miss")
	attempts = _logged("film.attempt")
	check(attempts.size() == 1 and attempts[0]["potted"] == false and attempts[0]["in_off"] == false, "logged: %s" % [attempts])

	strip.button("again").pressed.emit()
	var in_off := _strike_that(shot, true)
	check(not in_off.is_empty(), "a strike that goes in off")
	_mark_log()
	main.harness_film_shot(in_off)
	main.skip_shot()
	await _until_stopped(main)
	state = main.harness_film_state()
	check_eq([state["result"], state["strip"]["line"]], ["In-off", "In-off"], "the result line for an in-off")
	attempts = _logged("film.attempt")
	check(attempts.size() == 1 and attempts[0]["in_off"] == true, "logged as in off: %s" % [attempts])
	var cue: Dictionary = main.harness_state()["balls"][int(main.harness_state()["cue_ball"])]
	check(cue["ball"] == "cue" and is_finite(float(cue["x"])) and is_finite(float(cue["y"])), "the white is back on the table: %s" % cue)
	check(state["cued"], "with his cue")

	# Show me: the filmed strike, with the strip and the dots as when watching.
	setup.set_tip(0.1, -0.1)
	var mine := setup.snapshot()
	_mark_log()
	strip.button("show_me").pressed.emit()
	state = main.harness_film_state()
	check(main.is_playing() and state["mode"] == "show_me" and state["phase"] == "moving", "Show me plays it: %s %s"
			% [state["mode"], state["phase"]])
	check(_same_at_start(main, shot), "from the position")
	check(state["strip"]["tip_dot"] == true and not String(state["strip"]["line"]).is_empty()
			and state["strip"]["line"] != shot["hint"], "the strip shows the tip and says it: %s" % [state["strip"]])
	check_near(state["strip"]["pace"], PullControl.power_for_speed(float(strike["speed_m_s"]),
			Physics.param("max_cue_speed_m_s", 10.0)), 1e-9, "and the pace")
	check(state["dots"] > 0 and state["potted_dots"] > 0, "the white's path and the black's in dots: %d, %d"
			% [state["dots"], state["potted_dots"]])
	check(state["ring"] != null, "the ring stays")
	_check_shown(main, [], "while the filmed strike plays")
	check(state["view"] and not aim.enabled, "the view button, no aiming")
	var view := hud.get_node("WatchButton") as Control
	check_eq(strip.covered_rect().end.x, view.position.x - HudScript.GAP, "the strip ends short of the view button")
	inputs = _logged("shot.input")
	check(inputs.size() == 1 and inputs[0]["strike_mode"] == "demo" and inputs[0]["mode"] == "film", "logged as a demo: %s" % [inputs])
	var simulated := _logged("shot.simulated")
	check(simulated.size() == 1, "simulated once")
	if simulated.size() == 1:
		var given: Dictionary = simulated[0]["bundle"]["strike"]
		check_eq([given["aim_rad"], given["tip_x"], given["tip_y"], given["elevation_rad"], given["speed_m_s"]],
				[strike["aim_rad"], strike["tip_x"], strike["tip_y"], strike["elevation_rad"], strike["speed_m_s"]],
				"the strike exactly as filmed")
	main.skip_shot()
	await _until_stopped(main)
	state = main.harness_film_state()
	check_eq([state["mode"], state["phase"]], ["yours", "after"], "then the table is his again")
	check_eq(Array(state["controls"]), ["again", "show_me", "next", "close"], "with the same buttons")
	check(state["strip"]["tip_dot"] == true and state["dots"] == 0 and state["ring"] != null,
			"the strip keeps what was shown, the dots go, the ring stays")
	check(state["controls_shown"] and not state["view"], "his controls are back")
	check_eq(_logged("film.attempt"), [], "a strike shown is not an attempt")
	check_eq([setup.tip_x, setup.tip_y, setup.speed_m_s], [mine["tip_x"], mine["tip_y"], mine["speed_m_s"]],
			"with his own cue on them")
	check_eq(_logged("app.error"), [], "and no error")

	strip.button("next").pressed.emit()
	state = main.harness_film_state()
	check_eq([state["n"], state["mode"], state["phase"], state["strip"]["tip_dot"]], [TRUMP_AT + 2, "yours", "ready", false],
			"Next: the next shot, hidden again")

	strip.button("close").pressed.emit()
	check(list.visible and main.harness_state()["mode"] == "home", "back at the list")
	check_eq([setup.tip_x, setup.tip_y], [0.2, 0.1], "the free table's cue is as it was left")
	check(_same(table.balls, free_before) and _same(main.harness_state()["balls"], free_before), "and its balls")
	main.free()


func test_without_the_allowance_the_aim_is_the_filmed_one() -> void:
	var main: MainScript = await _spawn()
	Settings.set_value("allow_for_side", false)
	var shot: Dictionary = FilmBreak.from_practice(Practice.load_all())["shots"][0]
	_open_pro_shot(main, 0)
	check_near((main.setup as ShotSetup).aim_rad, float(shot["strike"]["aim_rad"]), 1e-12, "the filmed aim itself")
	Settings.set_value("allow_for_side", Settings.DEFAULTS["allow_for_side"])
	main.free()


func test_a_break_is_watched_through_to_its_summary() -> void:
	var main: MainScript = await _spawn()
	main.break_path = SAMPLE
	var hud := main.get_node("Hud")
	var menu: PracticeMenu = hud.get_node("PracticeMenu")
	var strip: ShotStrip = hud.get_node("ShotStrip")
	var summary: ExhibitionSummary = hud.get_node("ExhibitionSummary")
	var rig: CameraRig = main.get_node("CameraRig")
	var film: FilmedShots = main.get_node("FilmedShots")
	(hud.get_node("HomeScreen") as HomeScreen).button("practice").pressed.emit()
	check(menu.is_row_enabled("break"), "the break's row is on")
	_mark_log()
	menu.control("break").pressed.emit()
	check_eq(_logged("practice.opened"), [{"row": "break"}], "the row is logged")
	check_eq([main.harness_state()["mode"], main.harness_state()["screen"]], ["film", "film"], "the filmed shots' screen")
	var state := main.harness_film_state()
	check_eq([state["set"], state["mode"], state["phase"], state["n"], state["of"]], ["film_break_sample", "watching", "moving", 1, 3],
			"watching from the first shot")
	check(main.is_playing(), "which plays")
	check_eq([state["strip"]["title"], state["strip"]["break"], state["strip"]["tip_dot"]], ["1 of 3 · Brown", "0", true],
			"the strip: the shot, the break so far, the tip")
	check(state["strip"]["pace"] >= 0.0 and not String(state["strip"]["line"]).is_empty(), "the pace and the words")
	check_eq([Array(state["controls"]), Array(state["dimmed"])], [["back", "pause", "forward", "your_shot", "close"],
			["back"]], "its controls")
	check_eq(Array(state["strip"]["controls"]), Array(state["controls"]), "on the strip")
	check(state["dots"] > 0 and state["potted_dots"] > 0 and state["ring"] == null, "the dotted path, no ring")
	_check_shown(main, [], "watching")
	check(state["view"], "the view button shows")
	check(not (main.get_node("Guides/AimLine") as Node3D).visible, "no guides")
	var inputs := _logged("shot.input")
	check(inputs.size() == 1 and inputs[0]["strike_mode"] == "demo", "the filmed strike is logged as a demo: %s" % [inputs])
	var cameras := _logged("shot.camera")
	check(cameras.size() == 1 and cameras[0].get("reason", "") != "practice", "with the ordinary cameras: %s" % [cameras])

	await _wait_for(func() -> bool: return main.harness_film_state()["strip"]["break"] != "0" or not main.is_playing(),
			15.0, "the brown to drop")
	check(main.is_playing() and main.harness_film_state()["strip"]["break"] == "4",
			"the brown counts as it drops, the balls still moving: %s" % main.harness_film_state()["strip"]["break"])
	var points := [4, 11, 16]
	for i in 3:
		check_eq(main.harness_film_state()["n"], i + 1, "shot %d plays" % (i + 1))
		main.skip_shot()
		await _until_stopped(main)
		state = main.harness_film_state()
		check_eq([state["phase"], state["break_points"], state["strip"]["break"]], ["done", points[i], str(points[i])],
				"shot %d counted" % (i + 1))
		check(state["wait_s"] > 0.0 and main.harness_busy(), "a pause before the next")
		check(rig.is_held(), "on the whole table")
		if i == 2:
			_mark_log()
		film.advance(FilmedShots.PAUSE_S)
	check(summary.visible and summary.is_real_break(), "after the last shot, the break's summary")
	check_eq(summary.texts(), PackedStringArray(["16", "A. Player · 2026 Test event"]), "its points and whose it was")
	check_eq([main.harness_state()["mode"], main.harness_state()["screen"]], ["film", "break_summary"], "mode and screen")
	state = main.harness_film_state()
	check(not strip.visible and state["dots"] == 0 and not state["view"] and not main.harness_busy(), "over the table alone")
	check_eq(Array(state["summary"]), ["16", "A. Player · 2026 Test event"], "the harness reads it")
	check(rig.is_held(), "from the full-table view")
	var closed := _logged("film.closed")
	check(closed.size() == 1 and closed[0]["why"] == "summary", "logged: %s" % [closed])

	summary.control("again").pressed.emit()
	state = main.harness_film_state()
	check(not summary.visible and state["mode"] == "watching" and state["n"] == 1 and main.is_playing(), "Again watches from the first shot")
	check_eq(main.harness_state()["screen"], "film", "on its screen")
	for i in 3:
		strip.button("forward").pressed.emit()
	check(summary.visible, "Forward past the last shot ends the break too")
	check(not main.is_playing(), "with nothing left playing")
	summary.control("back").pressed.emit()
	check(menu.visible and not summary.visible, "Back returns to the Practice menu")
	check_eq([main.harness_state()["mode"], main.harness_state()["screen"]], ["home", "practice"], "mode and screen")
	check_eq(_logged("app.error"), [], "with no error")
	main.free()


func test_pausing_stepping_and_taking_a_shot_of_the_break() -> void:
	var main: MainScript = await _spawn()
	main.break_path = SAMPLE
	var hud := main.get_node("Hud")
	var menu: PracticeMenu = hud.get_node("PracticeMenu")
	var strip: ShotStrip = hud.get_node("ShotStrip")
	var rig: CameraRig = main.get_node("CameraRig")
	var shots: Array = FilmBreak.load_break(SAMPLE)["shots"]
	(hud.get_node("HomeScreen") as HomeScreen).button("practice").pressed.emit()
	menu.control("break").pressed.emit()
	_mark_log()
	strip.button("pause").pressed.emit()
	var state := main.harness_film_state()
	check(state["mode"] == "paused" and main.is_playing(), "Pause lets the shot finish")
	check_eq(Array(state["controls"]), ["back", "resume", "forward", "your_shot", "close"], "Resume in Pause's place")
	main.skip_shot()
	await _until_stopped(main)
	state = main.harness_film_state()
	check(state["phase"] == "done" and state["wait_s"] == 0.0 and not main.harness_busy(), "and nothing follows")

	strip.button("forward").pressed.emit()
	state = main.harness_film_state()
	check_eq([state["mode"], state["phase"], state["n"]], ["paused", "ready", 2], "Forward: the next shot, set up and waiting")
	check(not main.is_playing() and state["cued"], "its cue on the line, not yet struck")
	check(state["strip"]["title"] == "2 of 3 · Black" and state["strip"]["tip_dot"] == true and state["dots"] > 0,
			"the strip and the dots show before the strike")
	_check_shown(main, [], "paused")
	check(state["view"] and not (main.get_node("AimControl") as AimControl).enabled, "the view button, no aiming")
	check(not rig.is_held() and not rig.is_easing(), "the camera behind the white")
	check(_same(main.harness_state()["balls"], shots[1]["balls"]), "the position is on the table")
	strip.button("back").pressed.emit()
	check_eq(main.harness_film_state()["n"], 1, "Back steps back")
	strip.button("forward").pressed.emit()
	strip.button("resume").pressed.emit()
	state = main.harness_film_state()
	check(state["mode"] == "watching" and state["n"] == 2 and main.is_playing(), "Resume plays it")

	strip.button("your_shot").pressed.emit()
	state = main.harness_film_state()
	check_eq([state["mode"], state["phase"], state["n"]], ["yours", "ready", 2], "Your shot: the same shot, his")
	check(not main.is_playing(), "the filmed strike is dropped")
	check(state["controls_shown"] and state["dots"] == 0 and not state["view"], "his controls, no dots")
	var stop: Vector2 = shots[1]["stop"]
	check(state["ring"] != null and Vector2(state["ring"][0], state["ring"][1]).distance_to(stop) < 1e-4, "the ring")
	check_eq(Array(state["controls"]), ["back", "forward", "show_me", "watch", "close"], "with Watch to go back to the film")
	check_eq([state["strip"]["tip_dot"], state["strip"]["line"]], [false, shots[1]["hint"]], "the tip hidden, the hint shown")
	check_eq(_logged("app.error"), [], "the dropped shot is not reported")
	main.harness_film_shot(shots[1]["strike"])
	main.skip_shot()
	await _until_stopped(main)
	state = main.harness_film_state()
	check(String(state["result"]).begins_with("Potted"), "his attempt is judged: %s" % state["result"])
	check_eq(Array(state["controls"]), ["again", "show_me", "next", "watch", "close"], "Again, Show me, Next, Watch")

	strip.button("watch").pressed.emit()
	state = main.harness_film_state()
	check(state["mode"] == "watching" and state["n"] == 2 and main.is_playing(), "Watch goes back to watching, from this shot")
	check_eq(state["strip"]["break"], "4", "the break as it stood before it")
	_check_shown(main, [], "watching again")
	main.skip_shot()
	await _until_stopped(main)
	check_eq(main.harness_film_state()["strip"]["break"], "11", "and counts on")
	strip.button("close").pressed.emit()
	check(menu.visible and not strip.visible and main.harness_state()["screen"] == "practice", "the strip's Back returns to the menu")
	check_eq(_logged("app.error"), [], "with no error")
	main.free()


func test_a_filmed_strike_lines_up_before_it_is_played() -> void:
	var main: MainScript = await _spawn()
	main.break_path = SAMPLE
	main.film_pace = 0.2
	var hud := main.get_node("Hud")
	(hud.get_node("HomeScreen") as HomeScreen).button("practice").pressed.emit()
	_mark_log()
	(hud.get_node("PracticeMenu") as PracticeMenu).control("break").pressed.emit()
	var state := main.harness_film_state()
	check(not main.is_playing() and main._lining_up and state["cued"], "the cue stands on the line first")
	check((hud.get_node("ShotStrip") as ShotStrip).visible and state["dots"] > 0, "the strip and the dots are up before the strike")
	check(main.harness_busy(), "the harness waits through it")
	check_eq(_logged("shot.input"), [], "nothing struck yet")
	await _wait_for(main.is_playing, 10.0, "the filmed strike")
	check(not main._lining_up and _logged("shot.input").size() == 1, "then it is struck, once")
	(hud.get_node("ShotStrip") as ShotStrip).button("close").pressed.emit()
	check(not main.is_playing() and not main.harness_busy(), "leaving stops it")
	main.free()


func test_nothing_runs_each_frame_while_a_filmed_shot_waits() -> void:
	var main: MainScript = await _spawn()
	main.break_path = SAMPLE
	var hud := main.get_node("Hud")
	var strip: ShotStrip = hud.get_node("ShotStrip")
	_open_pro_shot(main, TRUMP_AT)
	await tree.process_frame
	await tree.process_frame
	_check_still(main, "his shot waiting for him")
	strip.button("close").pressed.emit()
	(hud.get_node("ProShotsList") as ProShotsList).control("back").pressed.emit()
	(hud.get_node("PracticeMenu") as PracticeMenu).control("break").pressed.emit()
	strip.button("pause").pressed.emit()
	main.skip_shot()
	await _until_stopped(main)
	strip.button("forward").pressed.emit()
	await tree.process_frame
	await tree.process_frame
	_check_still(main, "a paused shot waiting on its line")
	for i in 3:
		strip.button("forward").pressed.emit()
	await tree.process_frame
	await tree.process_frame
	check((hud.get_node("ExhibitionSummary") as Control).visible, "at the break's summary")
	_check_still(main, "the break's summary")
	main.free()


func test_watch_a_147_starts_from_the_menu_shows_each_stroke_and_returns_to_it() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var menu: PracticeMenu = hud.get_node("PracticeMenu")
	var strip: ShotStrip = hud.get_node("ShotStrip")
	var dots: PathDots = main.get_node("PathDots")
	var m: MatchController = main.get_node("Match")
	(hud.get_node("HomeScreen") as HomeScreen).button("practice").pressed.emit()
	_mark_log()
	menu.control("watch_147").pressed.emit()
	check_eq(_logged("practice.opened"), [{"row": "watch_147"}], "the row is logged")
	check(m.is_active() and m.is_exhibition(), "Watch a 147 starts")
	if not m.is_active():
		main.free()
		return
	check_eq(main.harness_state()["screen"], "match", "on the match's screen")
	m.pace = 0.2
	await _wait_for(func() -> bool: return main._lining_up, 20.0, "the 147's cue on its line")
	var shown := strip.shown()
	check(strip.visible and String(shown["title"]).begins_with("1 · "), "the strip names the stroke and its ball: %s" % [shown])
	check(shown["tip_dot"] == true and shown["pace"] > 0.0 and not String(shown["line"]).is_empty(), "its tip, in words too, and its pace")
	check_eq([Array(shown["controls"]), shown["break"]], [[], ""], "with no buttons and no break of its own")
	check((dots.shown()["dots"] as PackedVector2Array).size() > 0, "its path in dots before the strike")
	_check_shown(main, [], "the strip stands for the spin ball and the power bar")
	var board: Scoreboard = hud.get_node("Scoreboard")
	var watch: Control = hud.get_node("WatchButton")
	check(board.visible and watch.visible, "the scoreboard and the view button show")
	check(not strip.covered_rect().intersects(board.covered_rect()) and not strip.covered_rect().intersects(watch.get_global_rect())
			and not board.covered_rect().intersects(watch.get_global_rect()),
			"side by side: strip %s, scoreboard %s, view %s" % [strip.covered_rect(), board.covered_rect(), watch.get_global_rect()])
	check_eq([strip.covered_rect().position.y, strip.covered_rect().end.y], [board.covered_rect().position.y,
			board.covered_rect().end.y], "the strip and the scoreboard one even row")
	await _wait_for(main.is_playing, 5.0, "its strike")
	check((dots.shown()["dots"] as PackedVector2Array).size() > 0, "the dots stay while it plays")
	main.skip_shot()
	await _until_stopped(main)
	check_eq((dots.shown()["dots"] as PackedVector2Array).size(), 0, "and go once the balls stop")

	board.pause_button().pressed.emit()
	(hud.get_node("PauseMenu") as PauseMenu).button("quit").pressed.emit()
	check(menu.visible and not (hud.get_node("HomeScreen") as Control).visible and not m.is_active(),
			"Quit returns to the Practice menu")
	check_eq(main.harness_state()["screen"], "practice", "its screen")
	check(not strip.visible, "the strip goes with it")
	check_eq(_logged("app.error"), [], "with no error")
	await tree.process_frame
	main.free()


func test_the_harness_drives_the_menu_and_the_filmed_shots() -> void:
	var main: MainScript = await _spawn()
	main.break_path = SAMPLE
	var harness: Node = HarnessScript.new()
	harness.scene_provider = func() -> Node: return main
	tree.root.add_child(harness)
	var table: FreeTable = main.get_node("FreeTable")
	var strike: Dictionary = FilmBreak.from_practice(Practice.load_all())["shots"][TRUMP_AT]["strike"]
	_mark_log()

	var r: Dictionary = await harness.run_command("open_practice", {})
	check(r["ok"] and r["result"]["screen"] == "practice" and (r["result"]["rows"] as Dictionary).keys() == PracticeMenu.ROWS,
			"open_practice: %s" % r)
	check(r["ok"] and r["result"]["rows"]["break"]["enabled"] == true, "the rows say what can be chosen")
	r = await harness.run_command("practice_row", {})
	check(not r["ok"] and str(r["error"]).contains("row"), "a row is needed: %s" % r)
	r = await harness.run_command("practice_row", {"row": "nope"})
	check(not r["ok"] and str(r["error"]).contains("nope"), "an unknown row: %s" % r)
	if not MainScript.SOLO_BUILT:
		r = await harness.run_command("practice_row", {"row": "solo"})
		check(not r["ok"] and str(r["error"]).contains(MainScript.SOLO_NOTE), "a row that is off says why: %s" % r)
	r = await harness.run_command("practice_row", {"row": "pro_shots"})
	check(r["ok"] and r["result"]["screen"] == "pro_shots", "the pro shots' list: %s" % [r.get("error")])
	r = await harness.run_command("practice_row", {"row": "pro_shots", "shot": 99})
	check(not r["ok"] and str(r["error"]).contains("99"), "no such pro shot: %s" % r)
	r = await harness.run_command("practice_row", {"row": "pro_shots", "shot": -1})
	check(not r["ok"], "nor a negative one")
	r = await harness.run_command("practice_row", {"row": "pro_shots", "shot": TRUMP_AT})
	check(r["ok"] and r["result"]["screen"] == "film" and r["result"]["film"]["n"] == TRUMP_AT + 1
			and r["result"]["film"]["mode"] == "yours", "a pro shot by its index: %s" % [r.get("error")])

	r = await harness.run_command("film_state", {})
	check(r["ok"], "film_state: %s" % [r.get("error")])
	if r["ok"]:
		var state: Dictionary = r["result"]
		for key: String in ["open", "set", "mode", "phase", "n", "of", "position", "controls", "dimmed", "result", "strip",
				"dots", "potted_dots", "ring", "view", "controls_shown", "cued", "playing", "summary"]:
			check(state.has(key), "film_state has %s" % key)
		check_eq([state["position"], state["strip"].get("title")], [TRUMP, "2 of 9 · Black"], "the shot and the strip's words")
		var sent: Variant = JSON.parse_string(JSON.stringify(state, "", true, true))
		check(sent is Dictionary and sent["ring"] is Array and sent["strip"]["tip"] is Array and sent["controls"] is Array,
				"it goes over the channel as JSON")
	r = await harness.run_command("film_shot", {"aim_rad": 0.0})
	check(not r["ok"] and str(r["error"]).contains("tip_x"), "a whole strike is needed: %s" % r)
	r = await harness.run_command("film_shot", strike)
	check(r["ok"] and not str(r["result"].get("shot_id", "")).is_empty() and main.is_playing(), "film_shot: %s" % r)
	main.skip_shot()
	r = await harness.run_command("wait_idle", {"timeout_s": 5})
	check(r["ok"], "wait_idle: %s" % r)
	check(str(main.harness_film_state()["result"]).begins_with("Potted"), "the shot was judged")
	r = await harness.run_command("film_press", {})
	check(not r["ok"] and str(r["error"]).contains("control"), "a control is needed: %s" % r)
	r = await harness.run_command("film_press", {"control": "pause"})
	check(not r["ok"] and str(r["error"]).contains("not on the strip"), "one not on offer: %s" % r)
	r = await harness.run_command("film_press", {"control": "show_me"})
	check(r["ok"] and r["result"]["mode"] == "show_me" and r["result"]["playing"] == true and r["result"]["dots"] > 0,
			"film_press show_me: %s" % [r.get("error")])
	r = await harness.run_command("film_shot", strike)
	check(not r["ok"] and str(r["error"]).contains("player's"), "no shot of his while the film's plays: %s" % r)
	main.skip_shot()
	r = await harness.run_command("wait_idle", {"timeout_s": 5})
	check(r["ok"], "wait_idle after Show me: %s" % r)
	r = await harness.run_command("dump_state", {})
	check(r["ok"] and r["result"]["mode"] == "film" and r["result"]["film"]["mode"] == "yours" and not r["result"].has("practice"),
			"dump_state has the filmed shots: %s" % [r.get("error")])
	r = await harness.run_command("film_press", {"control": "close"})
	check(r["ok"] and r["result"]["open"] == false and main.harness_state()["screen"] == "pro_shots", "film_press close: %s" % [r.get("error")])
	r = await harness.run_command("film_press", {"control": "again"})
	check(not r["ok"] and str(r["error"]).contains("not on screen"), "nothing to press off the screen: %s" % r)

	r = await harness.run_command("practice_row", {"row": "break"})
	check(r["ok"] and r["result"]["film"]["mode"] == "watching" and r["result"]["film"]["set"] == "film_break_sample",
			"the break: %s" % [r.get("error")])
	for i in 3:
		r = await harness.run_command("film_press", {"control": "forward"})
	check(r["ok"] and Array(r["result"]["summary"]) == ["16", "A. Player · 2026 Test event"] and r["result"]["open"] == false,
			"forward to the break's summary: %s" % r)
	r = await harness.run_command("film_press", {"control": "again"})
	check(r["ok"] and r["result"]["mode"] == "watching" and r["result"]["n"] == 1, "the summary's Again: %s" % [r.get("error")])
	for i in 3:
		r = await harness.run_command("film_press", {"control": "forward"})
	r = await harness.run_command("match_continue", {})
	check(r["ok"] and r["result"] == {"screen": "practice"}, "match_continue leaves the summary for the menu: %s" % r)

	r = await harness.run_command("practice_row", {"row": "pro_shots", "shot": 0})
	r = await harness.run_command("open_screen", {"name": "table"})
	check(r["ok"] and main.harness_state()["mode"] == "free_table" and _same(main.harness_state()["balls"], table.balls)
			and not (main.get_node("Hud/ShotStrip") as Control).visible, "open_screen leaves the filmed shots for the free table")
	r = await harness.run_command("practice_row", {"row": "pro_shots", "shot": 0})
	r = await harness.run_command("open_screen", {"name": "home"})
	check(r["ok"] and main.harness_state()["screen"] == "home" and (main.get_node("Hud/HomeScreen") as Control).visible,
			"and for Home")
	var commands := {}
	for line: Dictionary in _logged("harness.command"):
		commands[line["command"]] = true
	for command: String in ["open_practice", "practice_row", "film_state", "film_press", "film_shot"]:
		check(commands.has(command), "%s is logged" % command)
		check(HarnessScript.COMMANDS.has(command), "%s is a known command" % command)
	harness.free()
	main.free()


## The scene at Home; a filmed strike is struck at once.
func _spawn() -> MainScript:
	for key: String in Settings.DEFAULTS:
		Settings.set_value(key, Settings.DEFAULTS[key])
	var main := load("res://scenes/main.tscn").instantiate() as MainScript
	tree.root.add_child(main)
	await tree.process_frame
	main.film_pace = 0.0
	_mark_log()
	return main


## Home, Practice, Pro shots, the shot at `index`.
func _open_pro_shot(main: MainScript, index: int) -> void:
	var hud := main.get_node("Hud")
	(hud.get_node("HomeScreen") as HomeScreen).button("practice").pressed.emit()
	(hud.get_node("PracticeMenu") as PracticeMenu).control("pro_shots").pressed.emit()
	(hud.get_node("ProShotsList") as ProShotsList).control("shot_%d" % index).pressed.emit()


## Which stroke controls show (the rest hidden).
func _check_shown(main: MainScript, shown: Array, when: String) -> void:
	for control_name: String in STROKE_CONTROLS:
		check_eq((main.get_node("Hud/" + control_name) as Control).visible, shown.has(control_name),
				"%s: %s shown" % [when, control_name])


## Nothing asks for frames: no node of the screen processes and Perf has nothing active.
func _check_still(main: MainScript, when: String) -> void:
	check(not main.is_processing(), "%s: the scene does not process" % when)
	for node_name: String in ["FilmedShots", "OpponentShow"]:
		check(not main.get_node(node_name).is_processing(), "%s: %s does not process" % [when, node_name])
	check(not (main.get_node("ShotPlayer") as ShotPlayer).is_playing(), "%s: no shot plays" % when)
	check(not (main.get_node("CameraRig") as CameraRig).is_easing(), "%s: the camera is still" % when)
	var active: Array = (Perf.get("_active") as Dictionary).keys()
	# The table's reflections are captured over the scene's first frames, whatever is on it.
	active.erase(&"reflection_capture")
	check_eq(active, [], "%s: nothing keeps the game drawing" % when)


## A centre-ball strike on `shot`'s position that sends the cue ball into a pocket (in_off), or
## that pots neither it nor the shot's ball; {} when none of those tried does.
func _strike_that(shot: Dictionary, in_off: bool) -> Dictionary:
	var balls: Array[Dictionary] = []
	balls.assign(shot["balls"])
	var cue_ball := int(shot["cue_ball"])
	var from := Vector2(float(balls[cue_ball]["x"]), float(balls[cue_ball]["y"]))
	var aims: Array[float] = []
	if in_off:
		for pocket: Dictionary in Physics.table_shape()["pockets"]:
			var centre: Array = pocket["drop_centre"]
			aims.append((Vector2(float(centre[0]), float(centre[1])) - from).angle())
	else:
		for turn: float in [PI / 2.0, -PI / 2.0, PI, 0.9, -0.9]:
			aims.append(wrapf(float(shot["strike"]["aim_rad"]) + turn, -PI, PI))
	for aim in aims:
		for speed: float in [1.0, 2.5, 4.0]:
			var strike := {"aim_rad": aim, "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0, "speed_m_s": speed}
			var record: Variant = Physics.predict(balls, cue_ball, strike)
			if not record is OfsShotRecord:
				continue
			var finals: Array = (record as OfsShotRecord).final_balls()
			var cue_in := int(finals[cue_ball].get("pocket", -1)) >= 0
			var object_in := int(finals[int(shot["object_ball"])].get("pocket", -1)) >= 0
			if cue_in == in_off and (in_off or not object_in):
				return strike
	return {}


## Whether the shot now playing started from `shot`'s position, by its repro bundle.
func _same_at_start(_main: MainScript, shot: Dictionary) -> bool:
	var simulated := _logged("shot.simulated")
	if simulated.is_empty():
		return false
	var start: Array = simulated.back()["bundle"]["start"]["balls"]
	var balls: Array = shot["balls"]
	if start.size() != balls.size():
		return false
	for i in balls.size():
		var r: Array = start[i]["r"]
		if String(start[i]["ball"]) != String(balls[i]["ball"]) or float(r[0]) != float(balls[i]["x"]) \
				or float(r[1]) != float(balls[i]["y"]):
			return false
	return true


func _same(a: Array, b: Array) -> bool:
	if a.size() != b.size():
		return false
	for i in a.size():
		if String(a[i]["ball"]) != String(b[i]["ball"]) or int(a[i]["index"]) != int(b[i]["index"]) \
				or float(a[i]["x"]) != float(b[i]["x"]) or float(a[i]["y"]) != float(b[i]["y"]):
			return false
	return true


func _until_stopped(main: MainScript) -> void:
	for i in 240:
		if not main.is_playing():
			return
		await tree.process_frame
	failures.append("a shot still playing after 240 frames")


func _wait_for(condition: Callable, seconds: float, what: String) -> void:
	var deadline := Time.get_ticks_msec() + int(seconds * 1000.0)
	while not condition.call():
		if Time.get_ticks_msec() > deadline:
			failures.append("still waiting for %s after %.0f s" % [what, seconds])
			return
		await tree.process_frame


func _screens() -> Array:
	var changes: Array = []
	for line in _logged("screen.changed"):
		changes.append([line["from"], line["to"]])
	return changes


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
